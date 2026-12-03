"""Planning recipes and gross material demand, never actual dosing instructions."""
from datetime import date,timedelta
from decimal import Decimal,ROUND_CEILING
from django.core.exceptions import PermissionDenied,ValidationError
from django.db import transaction
from django.db.models import Q
from core.models import Organization,ModuleState
from core.services import require,require_plant_access,_audit
from catalog.models import Product
from catalog.calculation import uuid_value
from crm.services import text_field
from inventory.services import rows as stock_rows,authorize as stock_access,number
from orders.services import rows as order_rows,schedule
from .models import RecipeRevision

ZERO=Decimal("0")
UNITS=["kg","t","m3"]
def authorize(actor,org,permission="production.view"):
    require(actor,org,"production.view")
    require(actor,org,permission)
    if not ModuleState.objects.filter(organization=org,key="production",enabled=True).exists():
        raise PermissionDenied("Modul Výroba není zapnutý.")

def products(org,kind):
    if kind=="output":
        return Product.objects.filter(organization=org,active=True,category="concrete",unit="m3")
    if kind=="material":
        return Product.objects.filter(organization=org,active=True,category="material",unit__in=UNITS)
    raise ValidationError("Neplatný typ produktu.")

def serialize(r):
    return {"id":str(r.pk),"product_id":str(r.product_id),"product_name":r.product.name,"sku":r.product.sku,
        "version":r.version,"active":r.active,"ingredients":r.ingredients,"reason":r.reason,
        "author":r.author.username,"created_at":r.created_at.isoformat()}

@transaction.atomic
def revise(actor,org,plant_id,data):
    org=Organization.objects.select_for_update().get(pk=org.pk)
    authorize(actor,org,"production.manage")
    plant=require_plant_access(actor,org,plant_id)
    p=products(org,"output").filter(pk=uuid_value(data.get("product_id"))).first()
    if p is None:
        raise ValidationError("Vyberte aktivní beton v m³.")
    last=RecipeRevision.objects.filter(plant=plant,product=p).first()
    expected=last.version if last else 0
    if type(data.get("version")) is not int or data["version"]!=expected:
        raise ValidationError("Receptura byla změněna. Obnovte údaje.")
    active=data.get("active")
    if type(active) is not bool:
        raise ValidationError("Neplatný stav receptury.")
    values=data.get("ingredients")
    if not isinstance(values,list) or (active and not 1<=len(values)<=30) or (not active and (values or not last or not last.active)):
        raise ValidationError("Zadejte 1 až 30 složek, nebo prázdný seznam při zrušení platnosti.")
    ingredients=[]
    seen=set()
    for item in values:
        if not isinstance(item,dict):
            raise ValidationError("Neplatná složka.")
        mid=uuid_value(item.get("product_id"))
        if mid in seen:
            raise ValidationError("Složka se opakuje.")
        seen.add(mid)
        m=products(org,"material").filter(pk=mid).first()
        if m is None:
            raise ValidationError("Neplatný materiál nebo jednotka.")
        qty=number(item.get("per_m3"))
        if qty>Decimal("1000000"):
            raise ValidationError("Množství na m³ překračuje rozsah.")
        ingredients.append({"product_id":str(m.pk),"name":m.name,"sku":m.sku,"unit":m.unit,"per_m3":format(qty,".3f")})
    r=RecipeRevision.objects.create(plant=plant,product=p,version=expected+1,active=active,ingredients=ingredients,
        reason=text_field(data,"reason",500,True),author=actor)
    _audit(org,actor,"production.recipe_revised",r,after={"plant_id":str(plant.pk),"product_id":str(p.pk),"version":r.version,"active":active})
    return r

@transaction.atomic
def demand(actor,org,plant_id,day,days):
    org=Organization.objects.select_for_update().get(pk=org.pk)
    authorize(actor,org,"production.plan")
    stock_access(actor,org)
    plant=require_plant_access(actor,org,plant_id)
    try:
        start=date.fromisoformat(day)
        if not 1900<=start.year<=2199 or type(days) is not int or not 1<=days<=31:
            raise ValueError()
        end=start+timedelta(days=days)
    except (ValueError,TypeError,OverflowError) as exc:
        raise ValidationError("Zadejte období 1 až 31 dní.") from exc
    # Gross demand, not remaining production: no grade-specific actual production exists yet.
    orders=list(order_rows(actor,org).filter(plant=plant,status="planned",
        scheduled_at__gte=schedule(start.isoformat()+"T00:00",plant),
        scheduled_at__lt=schedule(end.isoformat()+"T00:00",plant))[:1001])
    if len(orders)>1000:
        raise ValidationError("Příliš mnoho objednávek. Zkraťte období.")
    volumes={}
    unknown_lines=0
    for o in orders:
        for line in o.calculation.snapshot["lines"]:
            if line["unit"]!="m3":
                continue
            if not line.get("category"):
                unknown_lines+=1
                continue
            if line["category"]!="concrete":
                continue
            pid=uuid_value(line["product_id"])
            old=volumes.setdefault(pid,{"product_id":str(pid),"name":line["name"],"m3":ZERO})
            old["m3"]+=Decimal(line["quantity"])
    revisions={r.product_id:r for r in RecipeRevision.objects.filter(plant=plant,product_id__in=volumes).order_by("product_id","-version").distinct("product_id")}
    missing=[]
    materials={}
    product_list=[]
    for pid,v in volumes.items():
        r=revisions.get(pid)
        product_list.append({**v,"m3":format(v["m3"],".3f"),"recipe_version":r.version if r and r.active else None})
        if r is None or not r.active:
            missing.append({"product_id":str(pid),"name":v["name"],"m3":format(v["m3"],".3f")})
            continue
        for line in r.ingredients:
            mid=line["product_id"]
            m=materials.setdefault(mid,{"product_id":mid,"name":line["name"],"sku":line["sku"],"unit":line["unit"],
                "required":ZERO,"known_stock":ZERO,"unknown_locations":0,"locations":0})
            m["required"]+=v["m3"]*Decimal(line["per_m3"])
    for s in stock_rows(plant).filter(product_id__in=materials):
        m=materials[str(s.product_id)]
        m["locations"]+=1
        if s.latest_balance is None:
            m["unknown_locations"]+=1
        else:
            m["known_stock"]+=s.latest_balance
    result=[]
    for m in materials.values():
        need=m["required"].quantize(Decimal(".001"),rounding=ROUND_CEILING)
        known=m["known_stock"]
        complete=m["locations"]>0 and m["unknown_locations"]==0
        result.append({**m,"required":format(need,".3f"),"known_stock":format(known,".3f"),
            "shortage":format(max(ZERO,need-known),".3f") if complete else None,
            "stock_complete":complete})
    return {"from":start.isoformat(),"until_exclusive":end.isoformat(),"order_count":len(orders),
        "products":product_list,"materials":sorted(result,key=lambda m:m["sku"]),"missing_recipes":missing,
        "unknown_lines":unknown_lines,"complete":not missing and not unknown_lines and all(m["stock_complete"] for m in result)}
