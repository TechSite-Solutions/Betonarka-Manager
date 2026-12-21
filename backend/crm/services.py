"""CRM owns customer records; all mutations are authorized and audited."""
import re
import secrets
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.db.models import Q
from core.models import ModuleState, Organization
from core.services import require, _audit
from .models import Customer, Contact, Site, InternalNote

FIELDS = ("kind","name","ico","dic","phone","email","billing_address")
LIMITS = {"kind":16,"name":200,"ico":8,"dic":32,"phone":64,"email":254,"billing_address":500}

def authorize(actor, org, permission):
    require(actor, org, permission)
    if not ModuleState.objects.filter(organization=org,key="crm",enabled=True).exists():
        raise PermissionDenied("Modul Zákazníci není zapnutý.")

def text_field(data,key,limit,required=False):
    value=data.get(key,"")
    if not isinstance(value,str) or len(value)>limit or (required and not value.strip()):
        raise ValidationError("Neplatné pole: "+key)
    return value.strip()

def phone_key(phone):
    return re.sub(r"[^0-9]","",phone)

def customer_values(data):
    values={k:text_field(data,k,LIMITS[k],k in {"kind","name"}) for k in FIELDS}
    if values["kind"] not in Customer.Kind.values:
        raise ValidationError("Neplatný typ zákazníka.")
    if values["ico"] and not re.fullmatch(r"[0-9]{8}",values["ico"]):
        raise ValidationError("IČO musí mít osm číslic.")
    if values["kind"]=="person" and (values["ico"] or values["dic"]):
        raise ValidationError("Pro IČO nebo DIČ vyberte firemního zákazníka.")
    values["phone_search"]=phone_key(values["phone"])
    return values

def customer_query(org, query="", include_archived=False):
    rows=Customer.objects.filter(organization=org)
    if not include_archived:
        rows=rows.filter(active=True)
    if query:
        match=Q(name__icontains=query)|Q(code__icontains=query)|Q(ico__icontains=query)|Q(email__icontains=query)|Q(contacts__name__icontains=query)
        if re.fullmatch(r"[+0-9() .-]+",query) and phone_key(query):
            digits=phone_key(query)
            match |= Q(phone_search__contains=digits)|Q(contacts__phone_search__contains=digits)
        rows=rows.filter(match).distinct()
    return rows

def get_customer(org, customer_id, lock=False):
    rows=Customer.objects.filter(organization=org,pk=customer_id)
    if lock:
        rows=rows.select_for_update()
    customer=rows.first()
    if customer is None:
        raise Customer.DoesNotExist()
    return customer

@transaction.atomic
def create_customer(actor, org, data):
    org=Organization.objects.select_for_update().get(pk=org.pk)
    authorize(actor,org,"crm.write")
    values=customer_values(data)
    code="ZK-"+secrets.token_hex(6).upper()
    customer=Customer(organization=org,code=code,**values)
    customer.full_clean()
    customer.save()
    _audit(org,actor,"customer.created",customer,after={"code":customer.code,"version":customer.version})
    return customer

@transaction.atomic
def update_customer(actor,org,customer_id,data):
    org=Organization.objects.select_for_update().get(pk=org.pk)
    authorize(actor,org,"crm.write")
    c=get_customer(org,customer_id,True)
    if type(data.get("version")) is not int or data["version"]!=c.version:
        raise ValidationError("Záznam byl změněn. Načtěte jej znovu.")
    reason=text_field(data,"reason",500,True)
    values=customer_values(data)
    active=data.get("active")
    if type(active) is not bool:
        raise ValidationError("Neplatný stav zákazníka.")
    values["active"]=active
    changed=[k for k,v in values.items() if getattr(c,k)!=v and k!="phone_search"]
    before={"version":c.version,"active":c.active}
    for key,value in values.items():
        setattr(c,key,value)
    c.version+=1
    c.full_clean()
    c.save()
    # Do not duplicate contact PII in the append-only general audit.
    _audit(org,actor,"customer.changed",c,before=before,
        after={"version":c.version,"active":c.active,"fields_changed":changed},reason=reason)
    return c

@transaction.atomic
def add_child(actor,org,customer_id,kind,data):
    org=Organization.objects.select_for_update().get(pk=org.pk)
    authorize(actor,org,"crm.write")
    c=get_customer(org,customer_id,True)
    if not c.active:
        raise ValidationError("Zákazník je archivován.")
    name=text_field(data,"name",200,True)
    if kind=="contacts":
        phone=text_field(data,"phone",64)
        obj=Contact(customer=c,name=name,phone=phone,phone_search=phone_key(phone),email=text_field(data,"email",254))
    elif kind=="sites":
        obj=Site(customer=c,name=name,address=text_field(data,"address",500,True))
    else:
        raise ValidationError("Neplatný typ záznamu.")
    obj.full_clean()
    obj.save()
    _audit(org,actor,"customer."+obj._meta.model_name+"_added",obj,after={"customer_id":str(c.pk)})
    return obj

@transaction.atomic
def add_note(actor,org,customer_id,data):
    org=Organization.objects.select_for_update().get(pk=org.pk)
    authorize(actor,org,"crm.notes")
    c=get_customer(org,customer_id,True)
    note=InternalNote.objects.create(customer=c,author=actor,text=text_field(data,"text",2000,True))
    # General audit readers must never see restricted note content.
    _audit(org,actor,"customer.internal_note_added",note,after={"customer_id":str(c.pk)})
    return note
