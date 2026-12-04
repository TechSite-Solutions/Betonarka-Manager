from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError
from django.http import JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_http_methods
from core.admin_views import scoped, body, fail
from crm.models import Customer
from crm.services import get_customer
from .models import CATEGORIES, UNITS, Product
from . import services as svc

def failure(exc):
    if isinstance(exc,(Customer.DoesNotExist,Product.DoesNotExist)):
        return JsonResponse({"error":"Záznam nenalezen."},status=404)
    return fail(exc)

def page_number(request):
    try:
        page=int(request.GET.get("page","1"))
        if not 1<=page<=10000:
            raise ValueError()
        return page
    except ValueError:
        raise ValidationError("Neplatná stránka.")

@never_cache
@csrf_protect
@require_http_methods(["GET","POST"])
def products(request,organization_id):
    org,error=scoped(request,organization_id)
    if error is not None:
        return error
    try:
        svc.authorize(request.user,org,"catalog.view")
        if request.method=="POST":
            return JsonResponse(svc.serialize(svc.create_product(request.user,org,body(request))),status=201)
        page=page_number(request)
        queryset=svc.product_query(org,request.GET.get("q","").strip()[:200],request.GET.get("archived")=="1")
        category=request.GET.get("category")
        unit=request.GET.get("unit")
        if category:
            if category not in dict(CATEGORIES):
                raise ValidationError("Neplatná kategorie produktu.")
            queryset=queryset.filter(category=category)
        if unit:
            if unit not in dict(UNITS):
                raise ValidationError("Neplatná měrná jednotka produktu.")
            queryset=queryset.filter(unit=unit)
        rows=list(queryset[(page-1)*50:page*50+1])
        return JsonResponse({"products":[svc.serialize(p) for p in rows[:50]],"page":page,"has_next":len(rows)>50})
    except (PermissionDenied,ValidationError,IntegrityError) as exc:
        return failure(exc)

@never_cache
@csrf_protect
@require_http_methods(["GET","POST"])
def product(request,organization_id,product_id):
    org,error=scoped(request,organization_id)
    if error is not None:
        return error
    try:
        svc.authorize(request.user,org,"catalog.view")
        p=svc.update_product(request.user,org,product_id,body(request)) if request.method=="POST" else svc.get_product(org,product_id)
        return JsonResponse(svc.serialize(p))
    except (PermissionDenied,ValidationError,IntegrityError,Product.DoesNotExist) as exc:
        return failure(exc)

@never_cache
@csrf_protect
@require_http_methods(["GET","POST"])
def prices(request,organization_id,product_id,customer_id=None):
    org,error=scoped(request,organization_id)
    if error is not None:
        return error
    try:
        svc.price_access(request.user,org,customer_id)
        if request.method=="POST":
            row=svc.revise_price(request.user,org,product_id,customer_id,body(request))
            return JsonResponse(svc.price_json(row),status=201)
        p=svc.get_product(org,product_id)
        c=get_customer(org,customer_id) if customer_id is not None else None
        rows=svc.price_rows(p,c)
        page=page_number(request)
        history=list(rows[(page-1)*25:page*25+1])
        effective,source=svc.resolve_unit_price(p,c)
        return JsonResponse({"current":svc.price_json(rows.first()),"effective":svc.price_json(effective),
            "source":source,"history":[svc.price_json(x) for x in history[:25]],"page":page,"has_next":len(history)>25})
    except (PermissionDenied,ValidationError,IntegrityError,Product.DoesNotExist,Customer.DoesNotExist) as exc:
        return failure(exc)
