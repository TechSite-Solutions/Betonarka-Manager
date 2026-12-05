"""Explicit order-local delivery corrections; no CRM or price mutation."""
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import transaction
from core.models import Organization
from core.services import _audit
from catalog.calculation import fingerprint,uuid_value
from crm.services import text_field
from .models import Order
from .services import DISPATCH_FIELDS, authorize, clear_pump_confirmation, detail, dispatch_fields, get_order, public_delivery, state

ADDRESS_FIELDS=("site_id","site_name","address")
CONTACT_FIELDS=("contact_id","contact_name","phone","email")
AUDITED_DELIVERY_FIELDS={"fraction": None, "pump_type": "none", "pump_length": None, "winter_mix": False}

def access(actor,org,order_id):
    authorize(actor,org,"orders.write")
    authorize(actor,org,"orders.delivery.write")
    order=get_order(actor,org,order_id,True)
    if order.status==Order.Status.PLANNED:
        authorize(actor,org,"orders.plan")
    return order

def blocked(order):
    if order.status==Order.Status.CANCELLED:
        return "Zrušenou objednávku nelze upravit."
    if order.confirmed_at is not None:
        return "Potvrzenou objednávku nelze upravit. Nejprve odvolejte potvrzení."
    if order.trips.filter(cancelled=False).exists() or order.trips.filter(departed_at__isnull=False).exists():
        return "Objednávka má nezrušenou nebo vypravenou jízdu. Nejprve vyřešte dopravu."
    if order.production_jobs.filter(cancelled=False).exists():
        return "Objednávka má nezrušený výrobní úkol. Nejprve vyřešte výrobu."
    customer=order.calculation.customer
    if customer.organization_id!=order.organization_id or not customer.active:
        return "Zákazník není dostupný."
    return None

def choices(order):
    # Only the customer of this authorized order, not an organization CRM directory.
    customer=order.calculation.customer
    sites=list(customer.sites.order_by("name","id").values("id","name","address")[:201])
    contacts=list(customer.contacts.order_by("name","id").values("id","name","phone","email")[:201])
    if len(sites)>200 or len(contacts)>200:
        raise ValidationError("Příliš mnoho kontaktů nebo staveb. Použijte samostatnou správu zákazníka.")
    for row in sites+contacts:
        row["id"]=str(row["id"])
    return {"sites":sites,"contacts":contacts,"main":{"name":customer.name,"phone":customer.phone,"email":customer.email}}

@transaction.atomic
def options(actor,org,order_id):
    org=Organization.objects.select_for_update().get(pk=org.pk)
    order=access(actor,org,order_id)
    reason=blocked(order)
    source=choices(order) if reason is None else None
    return {"order_id":str(order.pk),"version":order.version,"eligible":reason is None,"blocked_reason":reason,
        "delivery":public_delivery(order),"choices":source,"source_fingerprint":fingerprint(source) if source is not None else None}

@transaction.atomic
def change(actor,org,order_id,data):
    org=Organization.objects.select_for_update().get(pk=org.pk)
    order=access(actor,org,order_id)
    if type(data.get("version")) is not int or data["version"]!=order.version:
        raise ValidationError("Objednávka byla změněna. Načtěte ji znovu.")
    reason=text_field(data,"reason",500,True)
    if data.get("confirm_delivery_change") is not True:
        raise ValidationError("Potvrďte změnu údajů dodání.")
    return detail(apply_change(actor,org,order,data,reason))


def apply_change(actor,org,order,data,reason):
    authorize(actor,org,"orders.delivery.write")
    if order.status==Order.Status.PLANNED:
        authorize(actor,org,"orders.plan")
    blocked_reason=blocked(order)
    if blocked_reason:
        raise ValidationError(blocked_reason)
    address_mode=data.get("address_mode")
    contact_mode=data.get("contact_mode")
    if address_mode not in ("keep","site","manual") or contact_mode not in ("keep","contact","main","manual"):
        raise ValidationError("Neplatný způsob změny údajů dodání.")
    current=dict(order.delivery)
    updated=dict(current)
    source=None
    if address_mode=="site" or contact_mode in ("contact","main"):
        source=choices(order)
        if data.get("source_fingerprint")!=fingerprint(source):
            raise ValidationError("Kontakty nebo stavby zákazníka se změnily. Načtěte je znovu.")
    if address_mode=="site":
        site_id=str(uuid_value(data.get("site_id")))
        site=next((x for x in source["sites"] if x["id"]==site_id),None)
        if site is None:
            raise ValidationError("Stavba nepatří zákazníkovi.")
        updated.update(site_id=site["id"],site_name=site["name"],address=site["address"])
    elif address_mode=="manual":
        updated.update(site_id=None,site_name="",address=text_field(data,"address",500,True))
    if contact_mode=="contact":
        contact_id=str(uuid_value(data.get("contact_id")))
        contact=next((x for x in source["contacts"] if x["id"]==contact_id),None)
        if contact is None:
            raise ValidationError("Kontakt nepatří zákazníkovi.")
        updated.update(contact_id=contact["id"],contact_name=contact["name"],phone=contact["phone"],email=contact["email"])
    elif contact_mode=="main":
        main=source["main"]
        updated.update(contact_id=None,contact_name=main["name"],phone=main["phone"],email=main["email"])
    elif contact_mode=="manual":
        name=text_field(data,"contact_name",200,True)
        phone=text_field(data,"phone",64)
        email=text_field(data,"email",254)
        if email:
            validate_email(email)
        updated.update(contact_id=None,contact_name=name,phone=phone,email=email)
    if "dispatch_fields" in data:
        if not isinstance(data["dispatch_fields"],dict):
            raise ValidationError("Neplatné doplňující údaje dodání.")
        if data["dispatch_fields"] != {key: current.get(key) for key in DISPATCH_FIELDS}:
            fields=dispatch_fields(data["dispatch_fields"])
            if fields["pump_type"]=="none" and current.get("pump_notes"):
                fields["pump_notes"]=""
            if fields.get("pump_notes")=="" and "pump_notes" not in current:
                del fields["pump_notes"]
            if fields.get("winter_mix") is False and "winter_mix" not in current:
                del fields["winter_mix"]
            updated.update(fields)
    changed=[key for key in (*ADDRESS_FIELDS,*CONTACT_FIELDS,*DISPATCH_FIELDS) if current.get(key)!=updated.get(key)]
    if not changed:
        raise ValidationError("Nebyly provedeny žádné změny údajů dodání.")
    before=state(order)
    order.delivery=updated
    update_fields=["delivery","version","updated_at"]
    if order.pump_confirmed_at and ("pump_type" in changed or "pump_length" in changed or "address" in changed):
        clear_pump_confirmation(order)
        update_fields.extend(["pump_confirmed_at","pump_confirmed_by"])
    order.version+=1
    order.save(update_fields=update_fields)
    # Only structured delivery options belong in the permanent audit. Free-text fields stay redacted.
    before_values={}
    after_values={}
    for key,default in AUDITED_DELIVERY_FIELDS.items():
        if key in changed:
            before_values[key]=current.get(key,default)
            after_values[key]=updated.get(key,default)
    _audit(org,actor,"order.delivery_changed",order,before={**before,"delivery_values":before_values},
        after={**state(order),"changed_delivery_fields":changed,"delivery_values":after_values,
               "address_mode":address_mode,"contact_mode":contact_mode},reason=reason)
    return order
