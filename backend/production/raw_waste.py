"""Evidence-only raw material loss. No stock, valuation or production mutation."""
from django.core.exceptions import ValidationError
from django.db import transaction
from core.models import Organization
from core.services import _audit,require_plant_access
from catalog.calculation import uuid_value
from crm.services import text_field
from inventory.models import Storage
from inventory.services import authorize as stock_access,number,fmt
from .services import authorize
from .models import RawWasteObservation

UNITS=("kg","t","m3")

def access(actor,org,plant_id,write=False):
    authorize(actor,org,"production.raw_waste.record" if write else "production.view")
    stock_access(actor,org)
    return require_plant_access(actor,org,plant_id)

def sources(plant):
    return Storage.objects.filter(plant=plant,product__organization=plant.organization,
        product__category="material",product__unit__in=UNITS).select_related("product")

def serialize_source(s):
    return {"id":str(s.pk),"code":s.code,"name":s.name,"product_id":str(s.product_id),
        "product_name":s.product.name,"sku":s.product.sku,"unit":s.product.unit}

def rows(plant):
    return RawWasteObservation.objects.filter(plant=plant,storage__plant=plant).select_related("storage__product","author")

def serialize(w):
    return {"id":str(w.pk),"storage_id":str(w.storage_id),"storage_code":w.storage.code,
        "product_name":w.storage.product.name,"sku":w.storage.product.sku,"unit":w.unit,
        "quantity":fmt(w.quantity),"reference":w.reference,"reason":w.reason,
        "author":w.author.username,"created_at":w.created_at.isoformat(),
        "reconciliation_status":"pending","ledger_posted_by_observation":False}

@transaction.atomic
def observe(actor,org,plant_id,data):
    org=Organization.objects.select_for_update().get(pk=org.pk)
    plant=access(actor,org,plant_id,write=True)
    sid=uuid_value(data.get("storage_id"))
    request_id=uuid_value(data.get("request_id"))
    quantity=number(data.get("quantity"))
    unit=data.get("unit")
    if unit not in UNITS or data.get("confirm_measured") is not True:
        raise ValidationError("Potvrďte skutečné měření ve správné jednotce.")
    reference=text_field(data,"reference",80,True).upper()
    if len(reference)>80:
        raise ValidationError("Číslo dokladu je příliš dlouhé.")
    reason=text_field(data,"reason",500,True)
    existing=rows(plant).filter(request_id=request_id).first()
    if existing is not None:
        if (existing.author_id==actor.pk and existing.storage_id==sid and existing.quantity==quantity
            and existing.unit==unit and existing.reference==reference and existing.reason==reason):
            return existing
        raise ValidationError("Identifikátor požadavku byl již použit.")
    storage=sources(plant).filter(pk=sid).first()
    if storage is None:
        raise Storage.DoesNotExist()
    if unit!=storage.product.unit:
        raise ValidationError("Jednotka materiálu se změnila. Obnovte údaje.")
    if rows(plant).filter(reference=reference).exists():
        raise ValidationError("Doklad ztráty byl již evidován.")
    w=RawWasteObservation.objects.create(plant=plant,storage=storage,request_id=request_id,
        reference=reference,quantity=quantity,unit=unit,reason=reason,author=actor)
    _audit(org,actor,"production.raw_waste_observed",w,
        after={"plant_id":str(plant.pk),"storage_id":str(storage.pk),"quantity":fmt(quantity),"unit":unit,
               "reconciliation_status":"pending"},reason=reason)
    return w
