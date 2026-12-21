"""Server-side net price calculation. No VAT, order confirmation or stock mutation."""
import hashlib
import json
import re
from decimal import Decimal, ROUND_HALF_UP
from uuid import UUID

from django.core.exceptions import ValidationError, PermissionDenied
from django.db import IntegrityError, transaction
from django.http import JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_http_methods

from core.admin_views import scoped, body
from core.models import Organization
from core.services import _audit
from crm.models import Customer
from crm.services import get_customer, text_field
from .models import Calculation, Product
from .services import price_access, authorize, get_product, resolve_unit_price
from .views import failure, page_number

ZERO = Decimal("0")
CENT = Decimal("0.01")

def rounded(value):
    return value.quantize(CENT, rounding=ROUND_HALF_UP)

def amount(value):
    return format(rounded(value), ".2f")

def uuid_value(value):
    if not isinstance(value,str):
        raise ValidationError("Neplatný identifikátor.")
    try:
        return UUID(value)
    except ValueError as exc:
        raise ValidationError("Neplatný identifikátor.") from exc

def decimal_value(value,pattern):
    if not isinstance(value,str) or not re.fullmatch(pattern,value):
        raise ValidationError("Neplatné číslo.")
    return Decimal(value)

def fingerprint(snapshot):
    payload=json.dumps(snapshot,sort_keys=True,ensure_ascii=False,separators=(",",":"))
    return hashlib.sha256(payload.encode()).hexdigest()

def calculation_access(actor,org):
    price_access(actor,org,customer_id=True)
    authorize(actor,org,"pricing.calculate","pricing")

def calculate(actor,org,data):
    calculation_access(actor,org)
    customer=get_customer(org,uuid_value(data.get("customer_id")))
    if not customer.active:
        raise ValidationError("Zákazník je archivován.")
    inputs=data.get("lines")
    if not isinstance(inputs,list) or not 1<=len(inputs)<=50:
        raise ValidationError("Zadejte 1 až 50 položek.")
    seen=set()
    lines=[]
    subtotal=ZERO
    eligible=ZERO
    for item in inputs:
        if not isinstance(item,dict):
            raise ValidationError("Neplatná položka.")
        product_id=uuid_value(item.get("product_id"))
        if product_id in seen:
            raise ValidationError("Stejný produkt uveďte pouze jednou.")
        seen.add(product_id)
        p=get_product(org,product_id)
        quantity=decimal_value(item.get("quantity"),r"[0-9]{1,6}(?:\.[0-9]{1,3})?")
        if quantity<=ZERO or (p.unit in {"ks","trip"} and quantity!=quantity.to_integral_value()):
            raise ValidationError("Neplatné množství.")
        price,source=resolve_unit_price(p,customer)
        if price is None:
            raise ValidationError("Produkt nemá použitelnou cenu: "+p.sku)
        net=rounded(quantity*price.unit_price)
        subtotal+=net
        if source=="base":
            eligible+=net
        lines.append({"product_id":str(p.pk),"product_version":p.version,"sku":p.sku,
            "name":p.name,"category":p.category,"unit":p.unit,"quantity":format(quantity.normalize(),"f"),
            "price_revision_id":price.pk,"price_source":source,"unit_price":amount(price.unit_price),
            "net":amount(net)})
    terms=customer.commercial_terms.first()
    mode=data.get("mode","default")
    if mode not in ("default","none","percent","fixed","agreed_total"):
        raise ValidationError("Neplatný způsob výpočtu.")
    reason=""
    if mode!="default":
        authorize(actor,org,"pricing.override","pricing")
        reason=text_field(data,"reason",500,True)
    kind=terms.discount_kind if terms and mode=="default" else ("none" if mode=="default" else mode)
    value=terms.discount_value if terms and mode=="default" else ZERO
    if mode in ("percent","fixed","agreed_total"):
        value=decimal_value(data.get("value"),r"[0-9]{1,10}(?:\.[0-9]{1,2})?")
    if kind=="percent":
        if value>100:
            raise ValidationError("Sleva nesmí překročit 100 %.")
        discount=rounded(eligible*value/100)
    elif kind=="fixed":
        discount=min(eligible,value)
    elif kind=="agreed_total":
        discount=subtotal-value
    else:
        discount=ZERO
    total=rounded(subtotal-discount)
    snapshot={"schema":1,"currency":"CZK","tax_basis":"net",
        "customer_id":str(customer.pk),"customer_name":customer.name,"customer_code":customer.code,
        "customer_version":customer.version,"terms_revision_id":terms.pk if terms else None,
        "terms_version":terms.version if terms else 0,"lines":lines,"subtotal":amount(subtotal),
        "eligible_subtotal":amount(eligible),"mode":mode,"discount_kind":kind,
        "discount_value":amount(value),"adjustment":amount(-discount),"total":amount(total),
        "reason":reason}
    return customer,snapshot

def serialize_saved(row):
    return {"id":str(row.pk),"fingerprint":row.fingerprint,"snapshot":row.snapshot,
        "author":row.author.username,"created_at":row.created_at.isoformat()}

@transaction.atomic
def process(actor,org,data):
    # All catalog/CRM mutations use the same organization lock.
    org=Organization.objects.select_for_update().get(pk=org.pk)
    calculation_access(actor,org)
    action=data.get("action","preview")
    if action not in ("preview","save"):
        raise ValidationError("Neplatná operace.")
    if action=="save":
        key=uuid_value(data.get("request_id"))
        expected=data.get("fingerprint")
        if not isinstance(expected,str) or not re.fullmatch(r"[a-f0-9]{64}",expected):
            raise ValidationError("Nejprve vytvořte náhled kalkulace.")
        existing=Calculation.objects.filter(organization=org,request_id=key,author=actor).first()
        if existing:
            if existing.fingerprint!=expected:
                raise ValidationError("Identifikátor požadavku byl již použit.")
            return serialize_saved(existing)
    customer,snapshot=calculate(actor,org,data)
    digest=fingerprint(snapshot)
    if action=="preview":
        return {"fingerprint":digest,"snapshot":snapshot}
    if digest!=expected:
        raise ValidationError("Ceny nebo údaje se změnily. Přepočítejte kalkulaci.")
    row=Calculation.objects.create(organization=org,customer=customer,author=actor,
        request_id=key,fingerprint=digest,snapshot=snapshot)
    _audit(org,actor,"calculation.saved",row,after={"customer_id":str(customer.pk),"fingerprint":digest})
    return serialize_saved(row)

@never_cache
@csrf_protect
@require_http_methods(["GET","POST"])
def calculations(request,organization_id):
    org,error=scoped(request,organization_id)
    if error is not None:
        return error
    try:
        calculation_access(request.user,org)
        if request.method=="POST":
            data=body(request)
            result=process(request.user,org,data)
            return JsonResponse(result,status=201 if data.get("action")=="save" else 200)
        page=page_number(request)
        rows=Calculation.objects.filter(organization=org).select_related("author")
        records=list(rows[(page-1)*25:page*25+1])
        return JsonResponse({"calculations":[{"id":str(r.pk),"customer_name":r.snapshot["customer_name"],
            "total":r.snapshot["total"],"created_at":r.created_at.isoformat()} for r in records[:25]],
            "page":page,"has_next":len(records)>25})
    except (PermissionDenied,ValidationError,IntegrityError,Customer.DoesNotExist,Product.DoesNotExist) as exc:
        return failure(exc)

@never_cache
@require_http_methods(["GET"])
def calculation_detail(request,organization_id,calculation_id):
    org,error=scoped(request,organization_id)
    if error is not None:
        return error
    try:
        calculation_access(request.user,org)
        row=Calculation.objects.filter(organization=org,pk=calculation_id).select_related("author").first()
        if row is None:
            return JsonResponse({"error":"Kalkulace nenalezena."},status=404)
        return JsonResponse(serialize_saved(row))
    except (PermissionDenied,ValidationError) as exc:
        return failure(exc)
