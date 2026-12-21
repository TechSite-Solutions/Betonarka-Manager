"""Customer-wide commercial policy. Product-specific pricing belongs to the catalog/pricing module."""
import re
from decimal import Decimal
from django.core.exceptions import ValidationError
from django.db import transaction
from django.http import JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_http_methods
from django.core.exceptions import PermissionDenied
from django.db import IntegrityError
from core.admin_views import scoped, body
from core.models import Organization
from core.services import _audit
from .services import authorize, get_customer, text_field
from .models import CommercialTerms, Customer
from .views import handle_error

DEFAULTS = {"version":0,"discount_kind":"none","discount_value":"0.00","payment_days":None,
            "credit_limit":None,"rating":None,"tier":"new","priority":False}

def serialize(row):
    if row is None:
        return DEFAULTS.copy()
    return {"version":row.version,"discount_kind":row.discount_kind,"discount_value":format(row.discount_value,".2f"),
        "payment_days":row.payment_days,"credit_limit":None if row.credit_limit is None else format(row.credit_limit,".2f"),
        "rating":row.rating,"tier":row.tier,"priority":row.priority,
        "author":row.author.username,"reason":row.reason,"created_at":row.created_at.isoformat()}

def money(data,key,nullable=False):
    v=data.get(key)
    if nullable and v is None:
        return None
    if not isinstance(v,str) or not re.fullmatch(r"[0-9]{1,10}(?:\.[0-9]{1,2})?",v):
        raise ValidationError("Neplatná částka: "+key)
    return Decimal(v)

def integer(data,key,lower,upper):
    v=data.get(key)
    if v is not None and (type(v) is not int or not lower<=v<=upper):
        raise ValidationError("Neplatná hodnota: "+key)
    return v

@transaction.atomic
def revise(actor,org,customer_id,data):
    org=Organization.objects.select_for_update().get(pk=org.pk)
    authorize(actor,org,"crm.view")
    authorize(actor,org,"crm.terms.view")
    authorize(actor,org,"crm.terms.write")
    customer=get_customer(org,customer_id,True)
    if not customer.active:
        raise ValidationError("Zákazník je archivován.")
    previous=customer.commercial_terms.first()
    version=previous.version if previous else 0
    if type(data.get("version")) is not int or data["version"]!=version:
        raise ValidationError("Podmínky byly změněny. Načtěte je znovu.")
    kind=data.get("discount_kind")
    value=money(data,"discount_value")
    if kind not in ("none","percent","fixed") or (kind=="none" and value!=0) or (kind=="percent" and value>100):
        raise ValidationError("Neplatná sleva.")
    tier=data.get("tier")
    if tier not in ("new","standard","silver","gold","vip"):
        raise ValidationError("Neplatná úroveň zákazníka.")
    priority=data.get("priority")
    if type(priority) is not bool:
        raise ValidationError("Neplatná priorita.")
    row=CommercialTerms(customer=customer,version=version+1,discount_kind=kind,discount_value=value,
        payment_days=integer(data,"payment_days",0,365),credit_limit=money(data,"credit_limit",True),
        rating=integer(data,"rating",1,5),tier=tier,priority=priority,author=actor,
        reason=text_field(data,"reason",500,True))
    row.full_clean()
    row.save()
    _audit(org,actor,"customer.terms_revised",row,before={"version":version},after={"customer_id":str(customer.pk),"version":row.version})
    return row

@never_cache
@csrf_protect
@require_http_methods(["GET","POST"])
def terms(request,organization_id,customer_id):
    org,error=scoped(request,organization_id)
    if error is not None:
        return error
    try:
        authorize(request.user,org,"crm.view")
        authorize(request.user,org,"crm.terms.view")
        if request.method=="POST":
            return JsonResponse(serialize(revise(request.user,org,customer_id,body(request))),status=201)
        customer=get_customer(org,customer_id)
        rows=customer.commercial_terms.select_related("author")
        try:
            page=int(request.GET.get("page","1"))
            if not 1<=page<=10000:
                raise ValueError()
        except ValueError:
            raise ValidationError("Neplatná stránka.")
        history=list(rows[(page-1)*25:page*25+1])
        return JsonResponse({"current":serialize(rows.first()),"history":[serialize(x) for x in history[:25]],"page":page,"has_next":len(history)>25})
    except (PermissionDenied,ValidationError,IntegrityError,Customer.DoesNotExist) as exc:
        return handle_error(exc)
