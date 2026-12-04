"""Internal trip reservations, serialized with order changes by the organization lock."""
import re
from datetime import timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.db.models import Q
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
        "order_version":t.order.version,"order_confirmed":t.order.confirmed_at is not None,
        "mixer_id":str(t.mixer_id),"driver_id":str(t.driver_id),"pump_id":str(t.pump_id) if t.pump_id else None,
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

def reservation_fields(order, plant, data, exclude_trip=None):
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
    active = Trip.objects.filter(order__plant=plant, cancelled=False).exclude(pk=exclude_trip)
    conflict=Q(mixer=mixer)|Q(driver=driver)
    if pump:
        conflict|=Q(pump=pump)
    if active.filter(returned_at__isnull=True,starts_at__lt=end,ends_at__gt=start).filter(conflict).exists():
        raise ValidationError("Autodomíchávač, řidič nebo čerpadlo již má rezervaci v tomto čase.")
    other_trips = list(order.trips.filter(cancelled=False).exclude(pk=exclude_trip))
    if Decimal(progress(order, other_trips)["booked_m3"]) + qty > order_volume(order):
        raise ValidationError("Součet jízd překračuje objednané množství betonu.")
    product_id = select_grade(order, order.organization, data.get("product_id"), qty, other_trips)
    return {
        "mixer": mixer, "driver": driver, "pump": pump, "starts_at": start, "ends_at": end,
        "quantity_m3": qty, "planned_product_id": uuid_value(product_id),
    }


def reservation_state(trip):
    return {
        "order_id": str(trip.order_id), "mixer_id": str(trip.mixer_id), "driver_id": str(trip.driver_id),
        "pump_id": str(trip.pump_id) if trip.pump_id else None, "starts_at": trip.starts_at.isoformat(),
        "ends_at": trip.ends_at.isoformat(), "quantity_m3": str(trip.quantity_m3),
        "planned_product_id": str(trip.planned_product_id) if trip.planned_product_id else None,
    }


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
    fields = reservation_fields(order, plant, data)
    trip = Trip.objects.create(order=order, created_by=actor, **fields)
    _audit(org, actor, "transport.trip_created", trip, after=reservation_state(trip))
    return trip


@transaction.atomic
def edit_trip(actor, org, plant_id, trip_id, data):
    org = Organization.objects.select_for_update().get(pk=org.pk)
    authorize(actor, org, "transport.plan")
    require(actor, org, "orders.plan")
    require(actor, org, "orders.view")
    plant = require_plant_access(actor, org, plant_id)
    trip = trip_rows(plant).filter(pk=trip_id).first()
    if trip is None:
        raise Trip.DoesNotExist()
    order = get_order(actor, org, trip.order_id, lock=True)
    if type(data.get("version")) is not int or data["version"] != trip.version:
        raise ValidationError("Jízda byla změněna. Obnovte seznam.")
    if type(data.get("order_version")) is not int or data["order_version"] != order.version:
        raise ValidationError("Objednávka byla změněna. Obnovte seznam.")
    if stage(trip) != "reserved" or order.status != Order.Status.PLANNED:
        raise ValidationError("Upravit lze pouze dosud nevypravenou rezervaci naplánované objednávky.")
    if "order_id" in data:
        raise ValidationError("Objednávku jízdy nelze změnit.")
    reason = text_field(data, "reason", 500, True)
    if not data.get("product_id"):
        raise ValidationError("Vyberte druh betonu pro jízdu.")
    if order.confirmed_at is not None:
        proposed_grade = uuid_value(data["product_id"])
        proposed_quantity = decimal_value(data.get("quantity_m3"), r"[0-9]{1,4}(?:\.[0-9]{1,3})?")
        if proposed_grade != trip.planned_product_id or proposed_quantity != trip.quantity_m3:
            raise ValidationError("Pro změnu druhu nebo objemu betonu nejprve odvolejte potvrzení objednávky.")
    fields = reservation_fields(order, plant, data, exclude_trip=trip.pk)
    if all(getattr(trip, key) == value for key, value in fields.items()):
        raise ValidationError("Rezervace se nezměnila.")
    before = {**reservation_state(trip), "version": trip.version}
    trip.order = order
    for key, value in fields.items():
        setattr(trip, key, value)
    trip.version += 1
    trip.save(update_fields=[*fields, "version"])
    _audit(org, actor, "transport.trip_changed", trip, before=before,
        after={**reservation_state(trip), "version": trip.version}, reason=reason)
    return trip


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
