"""Explicit confirmation and trip execution. All mutations share the organization lock."""
import re
from decimal import Decimal
from django.core.exceptions import ValidationError, PermissionDenied
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from django.utils.timezone import now as execution_now
from core.models import Organization
from core.services import require, require_plant_access, _audit
from catalog.calculation import uuid_value
from catalog.models import Product
from crm.services import text_field
from orders.models import Order
from orders.services import get_order, require_confirmed_pump, state
from .models import Trip
from .services import authorize, trip_rows
from .progress import progress, stage
from .grades import validate_confirmation

@transaction.atomic
def confirm_order(actor,org,order_id,data):
    org=Organization.objects.select_for_update().get(pk=org.pk)
    authorize(actor,org,"transport.view")
    require(actor,org,"orders.confirm")
    order=get_order(actor,org,order_id,True)
    if type(data.get("version")) is not int or data["version"]!=order.version:
        raise ValidationError("Objednávka byla změněna. Obnovte seznam.")
    confirmed=data.get("confirmed")
    if type(confirmed) is not bool or confirmed==(order.confirmed_at is not None):
        raise ValidationError("Neplatná změna potvrzení.")
    if order.status!=Order.Status.PLANNED:
        raise ValidationError("Objednávka musí být interně naplánována.")
    reason=text_field(data,"reason",500,True)
    before=state(order)
    if confirmed:
        require_confirmed_pump(order)
        if order.production_jobs.filter(batches__waste_observation__isnull=False).exists():
            raise ValidationError("Objednávka má evidovaný odpad betonu. Nejdříve je nutné samostatné vypořádání.")
        # A partial closure leaves an unmet order; do not promise the original volume.
        if order.production_jobs.filter(closure__isnull=False).exists():
            raise ValidationError("Objednávka má částečně uzavřenou výrobu. Nejdříve je nutné samostatné vypořádání.")
        p=progress(order)
        if p["ordered_m3"] is None or Decimal(p["ordered_m3"])<=0 or Decimal(p["remaining_m3"])!=0:
            raise ValidationError("Nejprve rezervujte celý objem betonu.")
        validate_confirmation(order)
        ids={uuid_value(item["product_id"]) for item in order.calculation.snapshot["lines"]}
        if not order.calculation.customer.active or Product.objects.filter(organization=org,pk__in=ids,active=True).count()!=len(ids):
            raise ValidationError("Zákazník nebo produkt již není dostupný.")
        order.confirmed_at=timezone.now()
        order.confirmed_by=actor
    else:
        if order.trips.filter(departed_at__isnull=False).exists():
            raise ValidationError("Po vypravení jízdy nelze potvrzení odvolat.")
        order.confirmed_at=None
        order.confirmed_by=None
    order.version+=1
    order.save(update_fields=["confirmed_at","confirmed_by","version","updated_at"])
    _audit(org,actor,"order.confirmed" if confirmed else "order.confirmation_withdrawn",order,before=before,after=state(order),reason=reason)
    return order

def measured(data,key,zero_allowed=False):
    v=data.get(key)
    if not isinstance(v,str) or not re.fullmatch(r"[0-9]{1,4}(?:\.[0-9]{1,3})?",v):
        raise ValidationError("Neplatné skutečné množství.")
    n=Decimal(v)
    if not zero_allowed and n<=0:
        raise ValidationError("Množství musí být kladné.")
    return n

def execution_state(t):
    return {"order_id":str(t.order_id),"stage":stage(t),"version":t.version,
        "loaded_m3":str(t.loaded_m3) if t.loaded_m3 is not None else None,
        "delivered_m3":str(t.delivered_m3) if t.delivered_m3 is not None else None,
        "departed_at":t.departed_at.isoformat() if t.departed_at else None,
        "delivered_at":t.delivered_at.isoformat() if t.delivered_at else None,
        "returned_at":t.returned_at.isoformat() if t.returned_at else None}

@transaction.atomic
def execute(actor,org,plant_id,trip_id,data):
    org=Organization.objects.select_for_update().get(pk=org.pk)
    authorize(actor,org,"transport.execute")
    require(actor,org,"orders.view")
    plant=require_plant_access(actor,org,uuid_value(plant_id))
    t=trip_rows(plant).filter(pk=uuid_value(trip_id)).first()
    if t is None:
        raise Trip.DoesNotExist()
    if type(data.get("version")) is not int or data["version"]!=t.version:
        raise ValidationError("Jízda byla změněna. Obnovte seznam.")
    if t.order.status!=Order.Status.PLANNED or t.order.confirmed_at is None:
        raise ValidationError("Objednávka není potvrzena.")
    reason=text_field(data,"reason",500,True)
    action=data.get("action")
    current=stage(t)
    now=execution_now()
    before=execution_state(t)
    if action=="depart" and current=="reserved":
        require_confirmed_pump(t.order)
        if not t.starts_at<=now<t.ends_at:
            raise ValidationError("Vypravení je mimo rezervovaný čas. Upravte rezervaci.")
        if not t.mixer.active or not t.driver.active or (t.pump and not t.pump.active):
            raise ValidationError("Některý zdroj již není aktivní.")
        conflict=Q(mixer=t.mixer)|Q(driver=t.driver)
        if t.pump:
            conflict|=Q(pump=t.pump)
        if trip_rows(plant).exclude(pk=t.pk).filter(cancelled=False,departed_at__isnull=False,returned_at__isnull=True).filter(conflict).exists():
            raise ValidationError("Některý zdroj se dosud nevrátil z jiné jízdy.")
        qty=measured(data,"loaded_m3")
        if qty>t.quantity_m3:
            raise ValidationError("Naložené množství překračuje rezervaci.")
        t.loaded_m3=qty
        t.departed_at=now
    elif action=="deliver" and current=="dispatched":
        qty=measured(data,"delivered_m3",True)
        if qty>t.loaded_m3 or now<t.departed_at:
            raise ValidationError("Neplatné množství nebo čas dodání.")
        t.delivered_m3=qty
        t.delivered_at=now
    elif action=="return" and current=="delivered":
        if now<t.delivered_at:
            raise ValidationError("Neplatný čas návratu.")
        t.returned_at=now
    else:
        raise ValidationError("Tato změna stavu jízdy není povolena.")
    t.version+=1
    t.full_clean()
    t.save(update_fields=["loaded_m3","departed_at","delivered_m3","delivered_at","returned_at","version"])
    _audit(org,actor,"transport.trip_"+action,t,before=before,after=execution_state(t),reason=reason)
    return t
