"""Material reservations are planning commitments, never inventory movements."""
from decimal import Decimal, ROUND_CEILING, localcontext
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import F
from core.models import Organization
from core.services import require_plant_access,_audit
from catalog.calculation import uuid_value
from catalog.models import Product
from crm.services import text_field
from inventory.services import authorize as stock_access,rows as stock_rows,MAX
from orders.services import get_order
from orders.models import Order
from .services import authorize
from .models import RecipeRevision,ProductionJob,MaterialReservation,JobClosure

ZERO=Decimal("0")
def fmt(n):
    return None if n is None else format(n,".3f")

def access(actor,org,plant_id,write=False):
    authorize(actor,org,"production.plan" if write else "production.view")
    stock_access(actor,org)
    from orders.services import authorize as order_access
    order_access(actor,org,"orders.view")
    return require_plant_access(actor,org,plant_id)

def active_jobs(plant):
    return ProductionJob.objects.filter(order__plant=plant,cancelled=False)

def job_rows(plant):
    return ProductionJob.objects.filter(order__plant=plant).select_related(
        "recipe__product","order","author","closure__author").prefetch_related("reservations__product")

def remaining_reservation(r,job):
    with localcontext() as ctx:
        ctx.prec=50
        return (r.quantity*(job.quantity_m3-job.produced_m3)/job.quantity_m3).quantize(Decimal(".001"),rounding=ROUND_CEILING)

def closure_eligible(j):
    return (not j.cancelled and getattr(j,"closure",None) is None
        and ZERO<j.produced_m3<j.quantity_m3 and j.order.status=="planned"
        and j.order.confirmed_at is None and not j.order.trips.filter(departed_at__isnull=False).exists())

def serialize(j):
    closure=getattr(j,"closure",None)
    return {"id":str(j.pk),"order_id":str(j.order_id),"product_id":str(j.recipe.product_id),
        "product_name":j.recipe.product.name,"sku":j.recipe.product.sku,
        "recipe_version":j.recipe.version,"quantity_m3":fmt(j.quantity_m3),"produced_m3":fmt(j.produced_m3),"remaining_m3":fmt(ZERO if closure else j.quantity_m3-j.produced_m3),
        "unmet_m3":fmt(j.quantity_m3-j.produced_m3),"closure_eligible":closure_eligible(j),
        "closure":({"id":str(closure.pk),"reason":closure.reason,"author":closure.author.username,"created_at":closure.created_at.isoformat(),"planned_m3":fmt(closure.planned_m3),"produced_m3":fmt(closure.produced_m3)} if closure else None),
        "cancelled":j.cancelled,"version":j.version,"reason":j.reason,
        "author":j.author.username,"created_at":j.created_at.isoformat(),
        "materials":[{"product_id":str(r.product_id),"name":r.product.name,"sku":r.product.sku,
            "unit":r.product.unit,"quantity":fmt(r.quantity),"remaining_reserved":fmt(ZERO if closure or j.cancelled else remaining_reservation(r,j))} for r in j.reservations.all()]}

def availability(plant,product_ids=None):
    """Pool within a plant, without assigning a specific silo or predicting receipts."""
    stocks=stock_rows(plant)
    reservations=MaterialReservation.objects.filter(job__order__plant=plant,job__cancelled=False,job__closure__isnull=True,job__produced_m3__lt=F("job__quantity_m3")).select_related("job")
    if product_ids is not None:
        stocks=stocks.filter(product_id__in=product_ids)
        reservations=reservations.filter(product_id__in=product_ids)
    totals={}
    for r in reservations:
        amount=remaining_reservation(r,r.job)
        totals[r.product_id]=totals.get(r.product_id,ZERO)+amount
    ids=set(totals)
    locations=list(stocks)
    ids.update(s.product_id for s in locations)
    if product_ids is not None:
        ids.update(product_ids)
    products=Product.objects.filter(organization=plant.organization,pk__in=ids)
    values={p.pk:{"product_id":str(p.pk),"name":p.name,"sku":p.sku,"unit":p.unit,
        "known_stock":ZERO,"reserved":totals.get(p.pk,ZERO),"locations":0,"unknown_locations":0} for p in products}
    for s in locations:
        v=values[s.product_id]
        v["locations"]+=1
        if s.latest_balance is None:
            v["unknown_locations"]+=1
        else:
            v["known_stock"]+=s.latest_balance
    for v in values.values():
        complete=v["locations"]>0 and v["unknown_locations"]==0
        v["available"]=max(ZERO,v["known_stock"]-v["reserved"]) if complete else None
        v["deficit"]=max(ZERO,v["reserved"]-v["known_stock"]) if complete else None
        v["stock_complete"]=complete
    return values

def serialize_availability(values):
    return [{**v,**{k:fmt(v[k]) for k in ("known_stock","reserved","available","deficit")}}
        for v in sorted(values.values(),key=lambda x:x["sku"])]

def eligible_lines(order):
    if any(l["unit"]=="m3" and not l.get("category") for l in order.calculation.snapshot["lines"]):
        raise ValidationError("Starší kalkulace má nezařazené položky v m³.")
    return [l for l in order.calculation.snapshot["lines"] if l.get("category")=="concrete" and l["unit"]=="m3"]

@transaction.atomic
def options(actor,org,plant_id,order_id):
    org=Organization.objects.select_for_update().get(pk=org.pk)
    plant=access(actor,org,plant_id)
    order=get_order(actor,org,order_id)
    if order.plant_id!=plant.pk:
        raise Order.DoesNotExist()
    lines=eligible_lines(order)
    result=[]
    departed=order.trips.filter(departed_at__isnull=False).exists()
    for l in lines:
        r=RecipeRevision.objects.filter(plant=plant,product_id=l["product_id"]).first()
        existing=active_jobs(plant).filter(order=order,recipe__product_id=l["product_id"]).first()
        result.append({"product_id":l["product_id"],"name":l["name"],"quantity_m3":l["quantity"],
            "recipe_id":str(r.pk) if r and r.active else None,"recipe_version":r.version if r and r.active else None,
            "job_id":str(existing.pk) if existing else None})
    return {"order_id":str(order.pk),"order_version":order.version,
        "eligible":order.status=="planned" and not departed,"lines":result}

@transaction.atomic
def reserve(actor,org,plant_id,data):
    org=Organization.objects.select_for_update().get(pk=org.pk)
    plant=access(actor,org,plant_id,True)
    order=get_order(actor,org,uuid_value(data.get("order_id")),True)
    if order.plant_id!=plant.pk:
        raise Order.DoesNotExist()
    request_id=uuid_value(data.get("request_id"))
    pid=uuid_value(data.get("product_id"))
    recipe_id=uuid_value(data.get("recipe_id"))
    reason=text_field(data,"reason",500,True)
    existing=job_rows(plant).filter(order=order,request_id=request_id).first()
    if existing:
        if existing.author_id!=actor.pk or existing.recipe_id!=recipe_id or existing.recipe.product_id!=pid or existing.reason!=reason:
            raise ValidationError("Identifikátor požadavku byl již použit.")
        return existing
    if type(data.get("order_version")) is not int or data["order_version"]!=order.version:
        raise ValidationError("Objednávka byla změněna. Obnovte údaje.")
    if order.status!="planned" or order.trips.filter(departed_at__isnull=False).exists():
        raise ValidationError("Vyberte naplánovanou objednávku před vypravením první jízdy.")
    if not order.calculation.customer.active:
        raise ValidationError("Zákazník již není aktivní.")
    line=next((l for l in eligible_lines(order) if l["product_id"]==str(pid)),None)
    if line is None:
        raise ValidationError("Produkt není betonovou položkou objednávky.")
    r=RecipeRevision.objects.filter(plant=plant,product_id=pid,product__active=True).first()
    if r is None or not r.active or r.pk!=recipe_id:
        raise ValidationError("Receptura chybí nebo byla změněna. Obnovte údaje.")
    if active_jobs(plant).filter(order=order,recipe__product_id=pid).exists():
        raise ValidationError("Pro tuto položku již existuje aktivní výrobní úkol.")
    qty=Decimal(line["quantity"])
    needed={uuid_value(i["product_id"]):(qty*Decimal(i["per_m3"])).quantize(Decimal(".001"),rounding=ROUND_CEILING) for i in r.ingredients}
    if any(n>MAX for n in needed.values()):
        raise ValidationError("Potřeba materiálu překračuje povolený rozsah.")
    if Product.objects.filter(organization=org,active=True,category="material",pk__in=needed).count()!=len(needed):
        raise ValidationError("Některý materiál již není aktivní.")
    available=availability(plant,set(needed))
    missing=[]
    for mid,n in needed.items():
        v=available[mid]
        if v["available"] is None:
            missing.append(v["name"]+": neúplná evidence zásob")
        elif v["available"]<n:
            missing.append(v["name"]+": chybí "+fmt(n-v["available"])+" "+v["unit"])
    if missing:
        raise ValidationError("Nedostatek pro rezervaci: "+"; ".join(missing))
    j=ProductionJob.objects.create(order=order,recipe=r,quantity_m3=qty,request_id=request_id,reason=reason,author=actor)
    MaterialReservation.objects.bulk_create([MaterialReservation(job=j,product_id=mid,quantity=n) for mid,n in needed.items()])
    _audit(org,actor,"production.job_reserved",j,after={"order_id":str(order.pk),"recipe_id":str(r.pk),"version":1})
    return job_rows(plant).get(pk=j.pk)

@transaction.atomic
def cancel(actor,org,plant_id,job_id,data):
    org=Organization.objects.select_for_update().get(pk=org.pk)
    plant=access(actor,org,plant_id,True)
    j=job_rows(plant).filter(pk=job_id).first()
    if j is None:
        raise ProductionJob.DoesNotExist()
    if type(data.get("version")) is not int or data["version"]!=j.version or j.cancelled or j.produced_m3>0:
        raise ValidationError("Výrobní úkol byl změněn, zrušen nebo již obsahuje výrobu.")
    reason=text_field(data,"reason",500,True)
    j.cancelled=True
    j.version+=1
    j.save(update_fields=["cancelled","version"])
    _audit(org,actor,"production.job_cancelled",j,before={"cancelled":False,"version":j.version-1},
        after={"cancelled":True,"version":j.version},reason=reason)
    return j

@transaction.atomic
def close_partial(actor,org,plant_id,job_id,data):
    org=Organization.objects.select_for_update().get(pk=org.pk)
    plant=access(actor,org,plant_id)
    authorize(actor,org,"production.close")
    j=job_rows(plant).filter(pk=job_id).first()
    if j is None:
        raise ProductionJob.DoesNotExist()
    version=data.get("version")
    reason=text_field(data,"reason",500,True)
    request_id=uuid_value(data.get("request_id"))
    if type(version) is not int or version<1 or data.get("confirm_partial") is not True:
        raise ValidationError("Potvrďte částečné uzavření výrobního úkolu.")
    existing=getattr(j,"closure",None)
    if existing is not None:
        if existing.author_id==actor.pk and existing.expected_version==version and existing.reason==reason and existing.request_id==request_id:
            return j
        raise ValidationError("Výrobní úkol již byl uzavřen.")
    if j.version!=version or not closure_eligible(j):
        raise ValidationError("Lze uzavřít pouze částečně vyrobený úkol před potvrzením a vypravením objednávky.")
    event=JobClosure.objects.create(job=j,expected_version=version,request_id=request_id,
        planned_m3=j.quantity_m3,produced_m3=j.produced_m3,reason=reason,author=actor)
    j.version+=1
    j.save(update_fields=["version"])
    _audit(org,actor,"production.job_partially_closed",event,before={"job_id":str(j.pk),"version":version},
        after={"job_id":str(j.pk),"version":j.version,"planned_m3":fmt(j.quantity_m3),"produced_m3":fmt(j.produced_m3)},reason=reason)
    return job_rows(plant).get(pk=j.pk)
