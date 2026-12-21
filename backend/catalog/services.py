"""Tenant-scoped catalog and price revisions. Prices are net CZK per stable unit."""
import re
from decimal import Decimal
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.db.models import Q
from core.models import ModuleState, Organization
from core.services import require, _audit
from crm.services import authorize as authorize_crm, get_customer, text_field
from .models import Product, PriceRevision, CATEGORIES, UNITS

def authorize(actor,org,permission,module="catalog"):
    require(actor,org,permission)
    if not ModuleState.objects.filter(organization=org,key=module,enabled=True).exists():
        raise PermissionDenied("Modul není zapnutý.")

def get_product(org,product_id,lock=False):
    rows=Product.objects.filter(organization=org,pk=product_id)
    if lock:
        rows=rows.select_for_update()
    p=rows.first()
    if p is None:
        raise Product.DoesNotExist()
    return p

def serialize(p):
    return {"id":str(p.pk),"sku":p.sku,"name":p.name,"category":p.category,"unit":p.unit,
        "active":p.active,"version":p.version}

def product_query(org,q="",archived=False):
    rows=Product.objects.filter(organization=org)
    if not archived:
        rows=rows.filter(active=True)
    if q:
        rows=rows.filter(Q(name__icontains=q)|Q(sku__icontains=q))
    return rows

@transaction.atomic
def create_product(actor,org,data):
    org=Organization.objects.select_for_update().get(pk=org.pk)
    authorize(actor,org,"catalog.view")
    authorize(actor,org,"catalog.write")
    sku=text_field(data,"sku",40,True).upper()
    if not re.fullmatch(r"[A-Z0-9][A-Z0-9._-]{0,39}",sku):
        raise ValidationError("Kód produktu smí obsahovat písmena A–Z, číslice, tečku, podtržítko a pomlčku.")
    p=Product(organization=org,sku=sku,name=text_field(data,"name",200,True),
        category=text_field(data,"category",16,True),unit=text_field(data,"unit",8,True))
    p.full_clean()
    p.save()
    _audit(org,actor,"product.created",p,after=serialize(p))
    return p

@transaction.atomic
def update_product(actor,org,product_id,data):
    org=Organization.objects.select_for_update().get(pk=org.pk)
    authorize(actor,org,"catalog.view")
    authorize(actor,org,"catalog.write")
    p=get_product(org,product_id,True)
    if type(data.get("version")) is not int or data["version"]!=p.version:
        raise ValidationError("Produkt byl změněn. Načtěte jej znovu.")
    if type(data.get("active")) is not bool:
        raise ValidationError("Neplatný stav produktu.")
    reason=text_field(data,"reason",500,True)
    if data.get("sku",p.sku)!=p.sku or data.get("unit",p.unit)!=p.unit:
        raise ValidationError("Kód a měrná jednotka se nemění. Založte nový produkt.")
    before=serialize(p)
    p.name=text_field(data,"name",200,True)
    p.category=text_field(data,"category",16,True)
    p.active=data["active"]
    p.version+=1
    p.full_clean()
    p.save()
    _audit(org,actor,"product.changed",p,before=before,after=serialize(p),reason=reason)
    return p

def price_access(actor,org,customer_id=None,write=False):
    authorize(actor,org,"catalog.view")
    authorize(actor,org,"pricing.view","pricing")
    if write:
        authorize(actor,org,"pricing.write","pricing")
    if customer_id is not None:
        authorize_crm(actor,org,"crm.view")
        authorize_crm(actor,org,"crm.terms.view")
        if write:
            authorize_crm(actor,org,"crm.terms.write")

def price_rows(product,customer=None):
    return PriceRevision.objects.filter(product=product,customer=customer).select_related("author")

def price_json(row):
    if row is None:
        return {"version":0,"unit_price":None}
    return {"id":row.pk,"version":row.version,"unit_price":None if row.unit_price is None else format(row.unit_price,".2f"),
        "reason":row.reason,"author":row.author.username,"created_at":row.created_at.isoformat()}

def resolve_unit_price(product,customer=None):
    """Internal pricing contract. Exact customer price replaces base; no automatic stacking."""
    if customer is not None and customer.organization_id!=product.organization_id:
        raise PermissionDenied("Zákazník nepatří do organizace.")
    if not product.active or (customer is not None and not customer.active):
        return None,"unavailable"
    if customer is not None:
        override=price_rows(product,customer).first()
        if override is not None and override.unit_price is not None:
            return override,"individual"
    base=price_rows(product).first()
    if base is not None and base.unit_price is not None:
        return base,"base"
    return None,"unpriced"

@transaction.atomic
def revise_price(actor,org,product_id,customer_id,data):
    org=Organization.objects.select_for_update().get(pk=org.pk)
    price_access(actor,org,customer_id,True)
    product=get_product(org,product_id,True)
    customer=get_customer(org,customer_id,True) if customer_id is not None else None
    if not product.active or (customer is not None and not customer.active):
        raise ValidationError("Produkt nebo zákazník je archivován.")
    previous=price_rows(product,customer).first()
    version=previous.version if previous else 0
    if type(data.get("version")) is not int or data["version"]!=version:
        raise ValidationError("Cena byla změněna. Načtěte ji znovu.")
    if "unit_price" not in data:
        raise ValidationError("Cena je povinné pole.")
    value=data["unit_price"]
    if value is not None and (not isinstance(value,str) or not re.fullmatch(r"[0-9]{1,10}(?:\.[0-9]{1,2})?",value)):
        raise ValidationError("Neplatná cena.")
    row=PriceRevision(product=product,customer=customer,version=version+1,
        unit_price=None if value is None else Decimal(value),author=actor,
        reason=text_field(data,"reason",500,True))
    row.full_clean()
    row.save()
    _audit(org,actor,"price.revised",row,before={"version":version},after={"product_id":str(product.pk),"version":row.version,
        "customer_id":str(customer.pk) if customer else None})
    return row
