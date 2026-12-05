"""Internal order planning. No customer confirmation or production authorization."""
import re
from datetime import datetime, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from django.core.exceptions import ValidationError, PermissionDenied
from django.core.validators import validate_email
from django.db import transaction
from django.utils.timezone import now
from core.models import Organization, ModuleState, AuditEvent
from core.services import require, require_plant_access, visible_plants, _audit
from catalog.calculation import calculation_access, fingerprint, process, uuid_value
from catalog.models import Calculation, Product
from crm.services import text_field
from .models import Order

def authorize(actor,org,permission):
    require(actor,org,permission)
    if not ModuleState.objects.filter(organization=org,key="orders",enabled=True).exists():
        raise PermissionDenied("Modul Objednávky není zapnutý.")

def schedule(value,plant):
    if not isinstance(value,str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}",value):
        raise ValidationError("Zadejte datum a čas betonárny.")
    try:
        local=datetime.strptime(value,"%Y-%m-%dT%H:%M")
        zone=ZoneInfo(plant.timezone)
        a=local.replace(tzinfo=zone,fold=0)
        b=local.replace(tzinfo=zone,fold=1)
        if a.utcoffset()!=b.utcoffset():
            raise ValueError()
        return a.astimezone(timezone.utc)
    except (ValueError,ZoneInfoNotFoundError,OverflowError) as exc:
        raise ValidationError("Neplatný nebo nejednoznačný místní čas.") from exc

def require_free_order_time(plant, scheduled):
    """Call under the organization lock shared by all order writers."""
    if Order.objects.filter(plant=plant, scheduled_at=scheduled).exclude(status=Order.Status.CANCELLED).exists():
        raise ValidationError("Tento čas je už obsazený jinou objednávkou. Vyberte jinou minutu.")


def rows(actor,org):
    authorize(actor,org,"orders.view")
    return Order.objects.filter(organization=org,plant__in=visible_plants(actor,org)).select_related("plant","calculation","created_by")

def get_order(actor,org,order_id,lock=False):
    queryset=rows(actor,org).filter(pk=order_id)
    if lock:
        queryset=queryset.select_for_update(of=("self",))
    order=queryset.first()
    if order is None:
        raise Order.DoesNotExist()
    return order

def pump_status(order):
    if order.status == Order.Status.CANCELLED or order.delivery.get("pump_type") not in ("small", "large"):
        return "not_required"
    return "confirmed" if order.pump_confirmed_at else "pending"


def require_confirmed_pump(order):
    if pump_status(order) == "pending":
        raise ValidationError("Nejprve zaznamenejte potvrzení čerpadla od dodavatele.")


def clear_pump_confirmation(order):
    order.pump_confirmed_at = None
    order.pump_confirmed_by = None


def state(order):
    return {"version":order.version,"status":order.status,"scheduled_at":order.scheduled_at.isoformat(),
        "plant_id":str(order.plant_id),"calculation_id":str(order.calculation_id),
        "confirmed_at":order.confirmed_at.isoformat() if order.confirmed_at else None,"confirmed_by_id":order.confirmed_by_id,
        "pump_confirmation":pump_status(order)}

def summary(order):
    snap=order.calculation.snapshot
    return {"id":str(order.pk),**state(order),"plant_name":order.plant.name,
        "scheduled_local":order.scheduled_at.astimezone(ZoneInfo(order.plant.timezone)).strftime("%Y-%m-%dT%H:%M"),
        "timezone":order.plant.timezone,"customer_name":snap["customer_name"],
        "customer_code":snap["customer_code"],"total":snap["total"],"created_by":order.created_by.username}

def listing_summary(order):
    result = summary(order)
    result["dispatch_summary"] = {"address": order.delivery.get("address", ""),
        "items": [line["name"] + " · " + line["quantity"] + " " + ("m³" if line["unit"] == "m3" else line["unit"])
            for line in order.calculation.snapshot["lines"]]}
    return result


def detail(order):
    from .legacy_sources import origin_json
    history=AuditEvent.objects.filter(organization=order.organization,object_type="order",
        object_id=str(order.pk),action__in=["order.created","order.changed","order.delivery_changed","order.legacy_draft_created","order.confirmed","order.confirmation_withdrawn","order.pump_confirmed",
        "order.pump_confirmation_withdrawn"]).select_related("actor")[:100]
    from transport.progress import progress
    return {**summary(order),"delivery":public_delivery(order),"calculation":order.calculation.snapshot,"fulfillment":progress(order),"legacy_origin":origin_json(order),
        "history":[{"action":a.action,"actor":a.actor.username,"before":a.before,"after":a.after,
            "reason":a.reason,"created_at":a.created_at.isoformat()} for a in history]}

DISPATCH_FIELDS = ("fraction", "pump_type", "pump_length", "notes", "pump_notes", "winter_mix")


def public_delivery(order):
    return {key: value for key, value in order.delivery.items() if key != "_dispatch_submission"}


def dispatch_fields(data):
    fraction = text_field(data, "fraction", 20)
    if fraction and fraction not in ("0/4", "4/8", "8/16", "16/22", "0/22"):
        raise ValidationError("Vyberte platnou frakci.")
    pump = data.get("pump_type", "none")
    if pump not in ("none", "small", "large"):
        raise ValidationError("Vyberte platné čerpadlo.")
    length = data.get("pump_length")
    if pump == "large":
        if type(length) is not int or not 36 <= length <= 300:
            raise ValidationError("Zadejte celé metry ramene v rozsahu 36 až 300 m.")
    else:
        length = None
    fields = {"fraction": fraction, "pump_type": pump, "pump_length": length,
        "notes": text_field(data, "notes", 2000)}
    if "pump_notes" in data:
        note = text_field(data, "pump_notes", 2000)
        if pump != "none":
            fields["pump_notes"] = note
    if "winter_mix" in data:
        if type(data["winter_mix"]) is not bool:
            raise ValidationError("Neplatná volba zimního režimu.")
        fields["winter_mix"] = data["winter_mix"]
    return fields


def delivery_snapshot(customer,data):
    site_id=data.get("site_id")
    contact_id=data.get("contact_id")
    site=customer.sites.filter(pk=uuid_value(site_id)).first() if site_id else None
    contact=customer.contacts.filter(pk=uuid_value(contact_id)).first() if contact_id else None
    if (site_id and not site) or (contact_id and not contact):
        raise ValidationError("Kontakt nebo stavba nepatří zákazníkovi.")
    return {"site_id":str(site.pk) if site else None,"site_name":site.name if site else "",
        "address":site.address if site else text_field(data,"address",500,True),
        "contact_id":str(contact.pk) if contact else None,
        "contact_name":contact.name if contact else customer.name,
        "phone":contact.phone if contact else customer.phone,
        "email":contact.email if contact else customer.email}

@transaction.atomic
def create_order(actor,org,data):
    org=Organization.objects.select_for_update().get(pk=org.pk)
    authorize(actor,org,"orders.view")
    authorize(actor,org,"orders.write")
    # Calculations are organization-wide until a scoped calculation workflow is introduced.
    calculation_access(actor,org)
    plant=require_plant_access(actor,org,uuid_value(data.get("plant_id")))
    calculation=Calculation.objects.filter(organization=org,pk=uuid_value(data.get("calculation_id"))).select_related("customer").first()
    if calculation is None:
        raise Order.DoesNotExist()
    customer=calculation.customer
    if customer.organization_id!=org.pk or not customer.active:
        raise ValidationError("Zákazník není dostupný.")
    ids={uuid_value(item["product_id"]) for item in calculation.snapshot["lines"]}
    if Product.objects.filter(organization=org,pk__in=ids,active=True).count()!=len(ids):
        raise ValidationError("Některé produkty již nejsou dostupné.")
    if Order.objects.filter(calculation=calculation).exists():
        raise ValidationError("Z této kalkulace již vznikla objednávka.")
    scheduled=schedule(data.get("scheduled_local"),plant)
    require_free_order_time(plant,scheduled)
    order=Order.objects.create(organization=org,plant=plant,calculation=calculation,
        scheduled_at=scheduled,delivery=delivery_snapshot(customer,data),created_by=actor)
    _audit(org,actor,"order.created",order,after=state(order))
    return order

@transaction.atomic
def create_dispatch_order(actor, org, data):
    """Save a reviewed price and its draft order together, with exact replay."""
    org = Organization.objects.select_for_update().get(pk=org.pk)
    authorize(actor, org, "orders.view")
    authorize(actor, org, "orders.write")
    calculation_access(actor, org)
    plant = require_plant_access(actor, org, uuid_value(data.get("plant_id")))
    scheduled = schedule(data.get("scheduled_local"), plant)
    payload = data.get("dispatch")
    if not isinstance(payload, dict):
        raise ValidationError("Neplatné údaje objednávky.")
    key = uuid_value(payload.get("request_id"))
    signed = fingerprint(data)
    saved = Calculation.objects.filter(organization=org, request_id=key, author=actor).first()
    if saved is not None:
        existing = rows(actor, org).filter(calculation=saved).first()
        if existing and existing.delivery.get("_dispatch_submission") == signed:
            return existing, False
        raise ValidationError("Identifikátor požadavku byl již použit.")
    require_free_order_time(plant,scheduled)
    saved_data = process(actor, org, {
        "action": "save", "request_id": str(key), "fingerprint": payload.get("fingerprint"),
        "customer_id": payload.get("customer_id"),
        "lines": [{"product_id": payload.get("product_id"), "quantity": payload.get("quantity")}],
    })
    calculation = Calculation.objects.select_related("customer").get(pk=saved_data["id"])
    line = calculation.snapshot["lines"][0]
    if line["category"] != "concrete" or line["unit"] != "m3":
        raise ValidationError("Vyberte beton z katalogu s jednotkou m³.")
    delivery = delivery_snapshot(calculation.customer, data)
    if data.get("contact_id") is None:
        name = text_field(payload, "contact_name", 200)
        phone = text_field(payload, "phone", 64)
        email = text_field(payload, "email", 254)
        if email:
            validate_email(email)
        delivery.update(contact_name=name or delivery["contact_name"], phone=phone, email=email)
    if not delivery["phone"]:
        raise ValidationError("Zadejte telefon pro dodání.")
    delivery.update(dispatch_fields(payload), _dispatch_submission=signed)
    order = Order.objects.create(organization=org, plant=plant, calculation=calculation,
        scheduled_at=scheduled, delivery=delivery, created_by=actor)
    _audit(org, actor, "order.created", order, after=state(order))
    return order, True


def order_for_edit(actor,org,order_id,version):
    authorize(actor,org,"orders.write")
    order=get_order(actor,org,order_id,True)
    if type(version) is not int or version!=order.version:
        raise ValidationError("Objednávka byla změněna. Načtěte ji znovu.")
    return order


@transaction.atomic
def confirm_pump(actor, org, order_id, data):
    org = Organization.objects.select_for_update().get(pk=org.pk)
    authorize(actor, org, "orders.confirm")
    order = get_order(actor, org, order_id, True)
    if type(data.get("version")) is not int or data["version"] != order.version:
        raise ValidationError("Objednávka byla změněna. Načtěte ji znovu.")
    current = pump_status(order)
    confirmed = data.get("confirmed")
    if type(confirmed) is not bool or current == "not_required" or confirmed == (current == "confirmed"):
        raise ValidationError("Neplatná změna potvrzení čerpadla.")
    before = state(order)
    if confirmed:
        order.pump_confirmed_at = now()
        order.pump_confirmed_by = actor
    else:
        clear_pump_confirmation(order)
    order.version += 1
    order.save(update_fields=["pump_confirmed_at", "pump_confirmed_by", "version", "updated_at"])
    action = "order.pump_confirmed" if confirmed else "order.pump_confirmation_withdrawn"
    reason = "Potvrzení dodavatele zaznamenáno" if confirmed else "Potvrzení dodavatele odvoláno"
    _audit(org, actor, action, order, before=before, after=state(order), reason=reason)
    return order


@transaction.atomic
def change_order(actor,org,order_id,data):
    org=Organization.objects.select_for_update().get(pk=org.pk)
    order=order_for_edit(actor,org,order_id,data.get("version"))
    return apply_schedule_change(actor,org,order,data,text_field(data,"reason",500,True))


@transaction.atomic
def edit_order(actor,org,order_id,data):
    from .delivery import apply_change

    org=Organization.objects.select_for_update().get(pk=org.pk)
    order=order_for_edit(actor,org,order_id,data.get("version"))
    status_changed=data.get("status",order.status)!=order.status
    schedule_changed="scheduled_local" in data and schedule(data["scheduled_local"],order.plant)!=order.scheduled_at
    delivery_change=data.get("delivery_change")
    if "delivery_change" in data and not isinstance(delivery_change,dict):
        raise ValidationError("Neplatné údaje dodání.")
    if not (status_changed or schedule_changed or delivery_change):
        raise ValidationError("Nebyly provedeny žádné změny.")
    reason=text_field(data,"reason",500,status_changed) or "Úprava objednávky"
    if delivery_change:
        apply_change(actor,org,order,delivery_change,reason)
    if status_changed or schedule_changed:
        apply_schedule_change(actor,org,order,data,reason)
    return order


def apply_schedule_change(actor,org,order,data,reason):
    if order.status==Order.Status.CANCELLED:
        raise ValidationError("Zrušenou objednávku nelze upravit.")
    if order.confirmed_at is not None:
        raise ValidationError("Potvrzenou objednávku nelze měnit. Nejprve odvolejte potvrzení, pokud ještě nebyla vypravena jízda.")
    status=data.get("status",order.status)
    if status not in Order.Status.values:
        raise ValidationError("Neplatný stav.")
    if order.status==Order.Status.PLANNED or status==Order.Status.PLANNED:
        authorize(actor,org,"orders.plan")
    before=state(order)
    scheduled=schedule(data["scheduled_local"],order.plant) if "scheduled_local" in data else order.scheduled_at
    if scheduled!=order.scheduled_at and status!=Order.Status.CANCELLED:
        require_free_order_time(order.plant,scheduled)
    changed_time=scheduled!=order.scheduled_at
    order.scheduled_at=scheduled
    # Bookings must be explicitly released before a schedule/status change.
    from transport.models import Trip
    if (changed_time or status!=order.status) and Trip.objects.filter(order=order,cancelled=False).exists():
        raise ValidationError("Objednávka má nezrušené rezervace dopravy. Nejprve je zrušte.")
    from production.models import ProductionJob
    if (changed_time or status!=order.status) and ProductionJob.objects.filter(order=order,cancelled=False).exists():
        raise ValidationError("Objednávka má aktivní výrobní úkoly. Nejprve uvolněte rezervace materiálu.")
    if status==Order.Status.PLANNED:
        customer=order.calculation.customer
        ids={uuid_value(item["product_id"]) for item in order.calculation.snapshot["lines"]}
        if not customer.active or Product.objects.filter(organization=org,pk__in=ids,active=True).count()!=len(ids):
            raise ValidationError("Zákazník nebo produkt již není dostupný.")
    order.status=status
    update_fields=["scheduled_at","status","version","updated_at"]
    if order.pump_confirmed_at and (changed_time or status==Order.Status.CANCELLED):
        clear_pump_confirmation(order)
        update_fields.extend(["pump_confirmed_at","pump_confirmed_by"])
    order.version+=1
    order.save(update_fields=update_fields)
    _audit(org,actor,"order.changed",order,before=before,after=state(order),reason=reason)
    return order
