"""Internal trip reservations, serialized with order changes by the organization lock."""
import re
from datetime import timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.db.models import Q, Sum
from core.models import Organization, ModuleState
from core.services import require, require_plant_access, _audit
from catalog.calculation import uuid_value
from crm.services import text_field
from orders.models import Order
from orders.services import get_order, schedule
from .models import Resource, Trip
from .progress import order_volume, progress, stage
from .grades import select_grade, label

def authorize(actor,org,permission):
    require(actor,org,"transport.view")
    require(actor,org,permission)
    if not ModuleState.objects.filter(organization=org,key="transport",enabled=True).exists():
        raise PermissionDenied("Modul Doprava není zapnutý.")

def decimal_value(value,pattern):
    if not isinstance(value,str) or not re.fullmatch(pattern,value):
        raise ValidationError("Neplatná číselná hodnota.")
    number=Decimal(value)
    if number<=0:
        raise ValidationError("Hodnota musí být kladná.")
    return number

def resource_json(r):
    return {"id":str(r.pk),"plant_id":str(r.plant_id),"code":r.code,"name":r.name,"kind":r.kind,
        "capacity_m3":str(r.capacity_m3) if r.capacity_m3 is not None else None,
        "boom_m":str(r.boom_m) if r.boom_m is not None else None,"active":r.active,"version":r.version}

def trip_json(t,zone):
    observation=getattr(t,"return_observation",None)
    discrepancy=None if t.loaded_m3 is None or t.delivered_m3 is None else t.loaded_m3-t.delivered_m3
    return {"planned_grade":label(t),"delivery_discrepancy_m3":None if discrepancy is None else format(discrepancy,".3f"),
        "return_observation":({"id":str(observation.pk),"quantity_m3":format(observation.quantity_m3,".3f"),
            "unexplained_m3":format(observation.discrepancy_m3-observation.quantity_m3,".3f"),"reference":observation.reference,
            "reason":observation.reason,"author":observation.author.username,"created_at":observation.created_at.isoformat(),
            "reconciliation_status":"pending"} if observation else None),"id":str(t.pk),"order_id":str(t.order_id),"customer_name":t.order.calculation.snapshot["customer_name"],
        "mixer":t.mixer.name,"driver":t.driver.name,"pump":t.pump.name if t.pump else None,
        "starts_local":t.starts_at.astimezone(zone).strftime("%Y-%m-%dT%H:%M"),
        "ends_local":t.ends_at.astimezone(zone).strftime("%Y-%m-%dT%H:%M"),
        "quantity_m3":format(t.quantity_m3,".3f"),"cancelled":t.cancelled,"version":t.version,
        "stage":stage(t),"loaded_m3":None if t.loaded_m3 is None else format(t.loaded_m3,".3f"),
        "delivered_m3":None if t.delivered_m3 is None else format(t.delivered_m3,".3f"),
        "departed_at":t.departed_at.isoformat() if t.departed_at else None,
        "delivered_at":t.delivered_at.isoformat() if t.delivered_at else None,
        "returned_at":t.returned_at.isoformat() if t.returned_at else None}

def get_resource(plant,pk,kind=None):
    rows=Resource.objects.filter(plant=plant,pk=uuid_value(pk))
    if kind:
        rows=rows.filter(kind=kind,active=True)
    obj=rows.first()
    if obj is None:
        raise Resource.DoesNotExist()
    return obj

@transaction.atomic
def create_resource(actor,org,plant_id,data):
    org=Organization.objects.select_for_update().get(pk=org.pk)
    authorize(actor,org,"transport.manage")
    plant=require_plant_access(actor,org,uuid_value(plant_id))
    kind=data.get("kind")
    if kind not in Resource.Kind.values:
        raise ValidationError("Neplatný typ zdroje.")
    code=text_field(data,"code",40,True).upper()
    if not re.fullmatch(r"[A-Z0-9][A-Z0-9._-]{0,39}",code):
        raise ValidationError("Neplatný kód zdroje.")
    r=Resource(plant=plant,kind=kind,code=code,name=text_field(data,"name",200,True),
        capacity_m3=decimal_value(data.get("capacity_m3"),r"[0-9]{1,4}(?:\.[0-9]{1,3})?") if kind=="mixer" else None,
        boom_m=decimal_value(data.get("boom_m"),r"[0-9]{1,4}(?:\.[0-9])?") if kind=="pump" else None)
    r.full_clean()
    r.save()
    _audit(org,actor,"transport.resource_created",r,after=resource_json(r))
    return r

@transaction.atomic
def change_resource(actor,org,plant_id,resource_id,data):
    org=Organization.objects.select_for_update().get(pk=org.pk)
    authorize(actor,org,"transport.manage")
    plant=require_plant_access(actor,org,uuid_value(plant_id))
    r=get_resource(plant,resource_id)
    if type(data.get("version")) is not int or data["version"]!=r.version:
        raise ValidationError("Záznam byl změněn. Obnovte seznam.")
    active=data.get("active")
    if type(active) is not bool:
        raise ValidationError("Neplatný stav zdroje.")
    reason=text_field(data,"reason",500,True)
    if not active and Trip.objects.filter(cancelled=False,returned_at__isnull=True,order__plant=plant).filter(Q(mixer=r)|Q(driver=r)|Q(pump=r)).exists():
        raise ValidationError("Zdroj má nezrušené rezervace. Nejdříve je vyřešte.")
    before=resource_json(r)
    r.name=text_field(data,"name",200,True)
    r.active=active
    r.version+=1
    r.full_clean()
    r.save(update_fields=["name","active","version"])
    _audit(org,actor,"transport.resource_changed",r,before=before,after=resource_json(r),reason=reason)
    return r

def trip_rows(plant):
    return Trip.objects.filter(order__plant=plant).select_related("order__calculation","mixer","driver","pump","return_observation__author")

@transaction.atomic
def create_trip(actor,org,plant_id,data):
    org=Organization.objects.select_for_update().get(pk=org.pk)
    authorize(actor,org,"transport.plan")
    require(actor,org,"orders.plan")
    plant=require_plant_access(actor,org,uuid_value(plant_id))
    order=get_order(actor,org,uuid_value(data.get("order_id")),True)
    if order.plant_id!=plant.pk:
        raise Order.DoesNotExist()
    if order.status!=Order.Status.PLANNED:
        raise ValidationError("Rezervovat lze jen interně naplánovanou objednávku.")
    if type(data.get("order_version")) is not int or data["order_version"]!=order.version:
        raise ValidationError("Objednávka byla změněna. Obnovte seznam.")
    mixer=get_resource(plant,data.get("mixer_id"),Resource.Kind.MIXER)
    driver=get_resource(plant,data.get("driver_id"),Resource.Kind.DRIVER)
    pump=get_resource(plant,data["pump_id"],Resource.Kind.PUMP) if data.get("pump_id") else None
    start=schedule(data.get("starts_local"),plant)
    end=schedule(data.get("ends_local"),plant)
    if end<=start or end-start>timedelta(days=2):
        raise ValidationError("Rezervace musí trvat déle než nula a nejvýše 48 hodin.")
    qty=decimal_value(data.get("quantity_m3"),r"[0-9]{1,4}(?:\.[0-9]{1,3})?")
    if qty>mixer.capacity_m3:
        raise ValidationError("Množství překračuje kapacitu autodomíchávače.")
    active=trip_rows(plant).filter(cancelled=False)
    conflict=Q(mixer=mixer)|Q(driver=driver)
    if pump:
        conflict|=Q(pump=pump)
    if active.filter(returned_at__isnull=True,starts_at__lt=end,ends_at__gt=start).filter(conflict).exists():
        raise ValidationError("Autodomíchávač, řidič nebo čerpadlo již má rezervaci v tomto čase.")
    booked=Decimal(progress(order)["booked_m3"])
    if booked+qty>order_volume(order):
        raise ValidationError("Součet jízd překračuje objednané množství betonu.")
    product_id=select_grade(order,org,data.get("product_id"),qty)
    t=Trip.objects.create(order=order,planned_product_id=product_id,mixer=mixer,driver=driver,pump=pump,starts_at=start,ends_at=end,quantity_m3=qty,created_by=actor)
    _audit(org,actor,"transport.trip_created",t,after={"order_id":str(order.pk),"mixer_id":str(mixer.pk),
        "driver_id":str(driver.pk),"pump_id":str(pump.pk) if pump else None,"starts_at":start.isoformat(),
        "ends_at":end.isoformat(),"quantity_m3":str(qty),"planned_product_id":product_id})
    return t

@transaction.atomic
def cancel_trip(actor,org,plant_id,trip_id,data):
    org=Organization.objects.select_for_update().get(pk=org.pk)
    authorize(actor,org,"transport.plan")
    require(actor,org,"orders.plan")
    require(actor,org,"orders.view")
    plant=require_plant_access(actor,org,uuid_value(plant_id))
    t=trip_rows(plant).filter(pk=uuid_value(trip_id)).first()
    if t is None:
        raise Trip.DoesNotExist()
    if type(data.get("version")) is not int or data["version"]!=t.version or stage(t)!="reserved":
        raise ValidationError("Zrušit lze pouze dosud nevypravenou rezervaci.")
    reason=text_field(data,"reason",500,True)
    t.cancelled=True
    t.version+=1
    t.save(update_fields=["cancelled","version"])
    _audit(org,actor,"transport.trip_cancelled",t,before={"cancelled":False,"version":t.version-1},
        after={"order_id":str(t.order_id),"cancelled":True,"version":t.version},reason=reason)
    return t
