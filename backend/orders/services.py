"""Internal order planning. No customer confirmation or production authorization."""
import re
from datetime import datetime, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from django.core.exceptions import ValidationError, PermissionDenied
from django.db import transaction
from django.db.models import Q
from core.models import Organization, ModuleState, AuditEvent
from core.services import require, require_plant_access, visible_plants, _audit
from catalog.calculation import calculation_access, uuid_value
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

def state(order):
    return {"version":order.version,"status":order.status,"scheduled_at":order.scheduled_at.isoformat(),
        "plant_id":str(order.plant_id),"calculation_id":str(order.calculation_id),
        "confirmed_at":order.confirmed_at.isoformat() if order.confirmed_at else None,"confirmed_by_id":order.confirmed_by_id}

def summary(order):
    snap=order.calculation.snapshot
    return {"id":str(order.pk),**state(order),"plant_name":order.plant.name,
        "scheduled_local":order.scheduled_at.astimezone(ZoneInfo(order.plant.timezone)).strftime("%Y-%m-%dT%H:%M"),
        "timezone":order.plant.timezone,"customer_name":snap["customer_name"],
        "customer_code":snap["customer_code"],"total":snap["total"],"created_by":order.created_by.username}

def detail(order):
    from .legacy_sources import origin_json
    history=AuditEvent.objects.filter(organization=order.organization,object_type="order",
        object_id=str(order.pk),action__in=["order.created","order.changed","order.delivery_changed","order.legacy_draft_created","order.confirmed","order.confirmation_withdrawn"]).select_related("actor")[:100]
    from transport.progress import progress
    return {**summary(order),"delivery":order.delivery,"calculation":order.calculation.snapshot,"fulfillment":progress(order),"legacy_origin":origin_json(order),
        "history":[{"action":a.action,"actor":a.actor.username,"before":a.before,"after":a.after,
            "reason":a.reason,"created_at":a.created_at.isoformat()} for a in history]}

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
    order=Order.objects.create(organization=org,plant=plant,calculation=calculation,
        scheduled_at=schedule(data.get("scheduled_local"),plant),delivery=delivery_snapshot(customer,data),created_by=actor)
    _audit(org,actor,"order.created",order,after=state(order))
    return order

@transaction.atomic
def change_order(actor,org,order_id,data):
    org=Organization.objects.select_for_update().get(pk=org.pk)
    authorize(actor,org,"orders.write")
    order=get_order(actor,org,order_id,True)
    if type(data.get("version")) is not int or data["version"]!=order.version:
        raise ValidationError("Objednávka byla změněna. Načtěte ji znovu.")
    if order.status==Order.Status.CANCELLED:
        raise ValidationError("Zrušenou objednávku nelze upravit.")
    if order.confirmed_at is not None:
        raise ValidationError("Potvrzenou objednávku nelze měnit. Nejprve odvolejte potvrzení, pokud ještě nebyla vypravena jízda.")
    status=data.get("status",order.status)
    if status not in Order.Status.values:
        raise ValidationError("Neplatný stav.")
    if order.status==Order.Status.PLANNED or status==Order.Status.PLANNED:
        authorize(actor,org,"orders.plan")
    reason=text_field(data,"reason",500,True)
    before=state(order)
    order.scheduled_at=schedule(data["scheduled_local"],order.plant) if "scheduled_local" in data else order.scheduled_at
    # Bookings must be explicitly released before a schedule/status change.
    from transport.models import Trip
    if (order.scheduled_at.isoformat()!=before["scheduled_at"] or status!=order.status) and Trip.objects.filter(order=order,cancelled=False).exists():
        raise ValidationError("Objednávka má nezrušené rezervace dopravy. Nejprve je zrušte.")
    from production.models import ProductionJob
    if (order.scheduled_at.isoformat()!=before["scheduled_at"] or status!=order.status) and ProductionJob.objects.filter(order=order,cancelled=False).exists():
        raise ValidationError("Objednávka má aktivní výrobní úkoly. Nejprve uvolněte rezervace materiálu.")
    if status==Order.Status.PLANNED:
        customer=order.calculation.customer
        ids={uuid_value(item["product_id"]) for item in order.calculation.snapshot["lines"]}
        if not customer.active or Product.objects.filter(organization=org,pk__in=ids,active=True).count()!=len(ids):
            raise ValidationError("Zákazník nebo produkt již není dostupný.")
    order.status=status
    order.version+=1
    order.save(update_fields=["scheduled_at","status","version","updated_at"])
    _audit(org,actor,"order.changed",order,before=before,after=state(order),reason=reason)
    return order
