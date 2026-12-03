"""Record measured production; atomic output plus linked inventory issues."""
from hashlib import sha256
import json
from uuid import uuid5
from decimal import Decimal
from django.core.exceptions import ValidationError
from django.db import transaction
from core.models import Organization
from core.services import _audit
from catalog.calculation import uuid_value
from crm.services import text_field
from inventory.services import authorize as stock_access,rows as stock_rows,number,post_movement
from .services import authorize
from .jobs import access,job_rows,fmt
from .models import ProductionJob,ProductionBatch,BatchInput

def get_job(plant,job_id):
    j=job_rows(plant).filter(pk=job_id).first()
    if j is None:
        raise ProductionJob.DoesNotExist()
    return j

def batch_rows(job):
    return job.batches.select_related("author","void_record__author","waste_observation__author").prefetch_related("inputs__movement__storage__product")

def serialize(b):
    totals={}
    lines=[]
    for i in b.inputs.all():
        m=i.movement
        p=m.storage.product
        totals[str(p.pk)]=totals.get(str(p.pk),Decimal("0"))-m.delta
        lines.append({"movement_id":str(m.pk),"storage_code":m.storage.code,"product_id":str(p.pk),
            "name":p.name,"unit":p.unit,"quantity":fmt(-m.delta)})
    variances=[]
    for i in b.job.recipe.ingredients:
        planned=b.quantity_m3*Decimal(i["per_m3"])
        actual=totals[i["product_id"]]
        variances.append({"product_id":i["product_id"],"name":i["name"],"unit":i["unit"],
            "norm":format(planned,".6f"),"actual":fmt(actual),"difference":format(actual-planned,".6f")})
    void=getattr(b,"void_record",None)
    waste=getattr(b,"waste_observation",None)
    return {"waste_observation":({"id":str(waste.pk),"quantity_m3":fmt(waste.quantity_m3),"reference":waste.reference,"reason":waste.reason,"author":waste.author.username,"created_at":waste.created_at.isoformat()} if waste else None),"void":({"id":str(void.pk),"reason":void.reason,"author":void.author.username,"created_at":void.created_at.isoformat()} if void else None),"id":str(b.pk),"reference":b.reference,"quantity_m3":fmt(b.quantity_m3),"reason":b.reason,
        "created_at":b.created_at.isoformat(),"author":b.author.username,"inputs":lines,"variances":variances}

@transaction.atomic
def input_options(actor,org,plant_id,job_id):
    org=Organization.objects.select_for_update().get(pk=org.pk)
    plant=access(actor,org,plant_id)
    j=get_job(plant,job_id)
    ids=[i["product_id"] for i in j.recipe.ingredients]
    locations=list(stock_rows(plant).filter(product_id__in=ids)[:1001])
    if len(locations)>1000:
        raise ValidationError("Příliš mnoho skladovacích míst.")
    closed=getattr(j,"closure",None) is not None
    return {"job_id":str(j.pk),"version":j.version,"closed":closed,"waste_eligible":not j.cancelled and j.order.status=="planned" and j.order.confirmed_at is None and not j.order.trips.filter(departed_at__isnull=False).exists(),"remaining_m3":fmt(Decimal("0") if closed else j.quantity_m3-j.produced_m3),
        "eligible":not closed and not j.cancelled and j.produced_m3<j.quantity_m3 and j.order.status=="planned",
        "ingredients":j.recipe.ingredients,
        "storages":[{"id":str(s.pk),"product_id":str(s.product_id),"code":s.code,
            "name":s.name,"balance":fmt(s.latest_balance),"sequence":s.latest_sequence or 0} for s in locations]}

@transaction.atomic
def record(actor,org,plant_id,job_id,data):
    org=Organization.objects.select_for_update().get(pk=org.pk)
    plant=access(actor,org,plant_id)
    authorize(actor,org,"production.record")
    stock_access(actor,org,"inventory.move")
    j=get_job(plant,job_id)
    ref=text_field(data,"reference",80,True).upper()
    if len(ref)>80:
        raise ValidationError("Číslo výrobní dávky je příliš dlouhé.")
    reason=text_field(data,"reason",500,True)
    request_id=uuid_value(data.get("request_id"))
    qty=number(data.get("quantity_m3"))
    version=data.get("version")
    if type(version) is not int or version<1:
        raise ValidationError("Neplatná verze úkolu.")
    items=data.get("inputs")
    if not isinstance(items,list) or not 1<=len(items)<=100:
        raise ValidationError("Zadejte skutečné výdeje ze skladů.")
    normalized={}
    for i in items:
        if not isinstance(i,dict):
            raise ValidationError("Neplatný výdej.")
        sid=uuid_value(i.get("storage_id"))
        seq=i.get("sequence")
        if sid in normalized or type(seq) is not int or seq<1:
            raise ValidationError("Sklad se opakuje nebo nemá platnou inventuru.")
        normalized[sid]=(number(i.get("quantity")),seq)
    fingerprint=sha256(json.dumps({"reference":ref,"reason":reason,"version":version,"quantity_m3":fmt(qty),
        "inputs":sorted((str(k),fmt(v[0]),v[1]) for k,v in normalized.items())},
        sort_keys=True,separators=(",",":")).encode()).hexdigest()
    existing=batch_rows(j).filter(request_id=request_id).first()
    if existing:
        if existing.author_id!=actor.pk or existing.fingerprint!=fingerprint:
            raise ValidationError("Identifikátor požadavku byl již použit.")
        return existing
    if version!=j.version or j.cancelled or getattr(j,"closure",None) is not None or j.order.status!="planned":
        raise ValidationError("Úkol byl změněn, zrušen nebo není naplánován.")
    if qty>j.quantity_m3-j.produced_m3:
        raise ValidationError("Skutečný objem překračuje zbývající plán úkolu.")
    if ProductionBatch.objects.filter(plant=plant,reference=ref).exists():
        raise ValidationError("Číslo výrobní dávky již existuje na této betonárně.")
    locations={s.pk:s for s in stock_rows(plant).filter(pk__in=normalized)}
    if len(locations)!=len(normalized):
        raise ValidationError("Některé skladovací místo není dostupné.")
    ingredients={uuid_value(i["product_id"]):i for i in j.recipe.ingredients}
    seen=set()
    for sid,(amount,seq) in normalized.items():
        s=locations[sid]
        if s.product_id not in ingredients or s.product.unit!=ingredients[s.product_id]["unit"]:
            raise ValidationError("Výdej neodpovídá složce nebo jednotce receptury.")
        seen.add(s.product_id)
        if s.latest_balance is None or s.latest_sequence!=seq or amount>s.latest_balance:
            raise ValidationError("Nedostatek nebo změna evidované zásoby. Ověřte skutečnost a obnovte údaje.")
    if seen!=set(ingredients):
        raise ValidationError("Zadejte měřený kladný výdej každé složky receptury.")
    b=ProductionBatch.objects.create(job=j,plant=plant,reference=ref,request_id=request_id,
        fingerprint=fingerprint,quantity_m3=qty,reason=reason,author=actor)
    for sid,(amount,seq) in sorted(normalized.items(),key=lambda x:str(x[0])):
        m=post_movement(actor,org,plant.pk,sid,{"kind":"issue","quantity":fmt(amount),
            "sequence":seq,"request_id":str(uuid5(b.pk,str(sid))),"reason":"Výrobní dávka "+ref})
        BatchInput.objects.create(batch=b,movement=m)
    j.produced_m3+=qty
    j.version+=1
    j.save(update_fields=["produced_m3","version"])
    _audit(org,actor,"production.batch_recorded",b,after={"job_id":str(j.pk),"version":j.version,"reference":ref})
    return batch_rows(j).get(pk=b.pk)
