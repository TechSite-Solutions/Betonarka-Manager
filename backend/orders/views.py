from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError
from django.http import JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_http_methods
from core.admin_views import scoped, body, fail
from catalog.calculation import uuid_value
from catalog.views import page_number
from .models import Order
from . import services as svc

def failure(exc):
    if isinstance(exc,Order.DoesNotExist):
        return JsonResponse({"error":"Objednávka nenalezena."},status=404)
    return fail(exc)

@never_cache
@csrf_protect
@require_http_methods(["GET","POST"])
def orders(request,organization_id):
    org,error=scoped(request,organization_id)
    if error is not None:
        return error
    try:
        if request.method=="POST":
            return JsonResponse(svc.detail(svc.create_order(request.user,org,body(request))),status=201)
        rows=svc.rows(request.user,org)
        if request.GET.get("plant"):
            rows=rows.filter(plant_id=uuid_value(request.GET["plant"]))
        if request.GET.get("status"):
            status=request.GET["status"]
            if status not in Order.Status.values:
                raise ValidationError("Neplatný stav.")
            rows=rows.filter(status=status)
        page=page_number(request)
        records=list(rows[(page-1)*50:page*50+1])
        return JsonResponse({"orders":[svc.summary(o) for o in records[:50]],"page":page,"has_next":len(records)>50})
    except (PermissionDenied,ValidationError,IntegrityError,Order.DoesNotExist) as exc:
        return failure(exc)

@never_cache
@csrf_protect
@require_http_methods(["GET","POST"])
def order(request,organization_id,order_id):
    org,error=scoped(request,organization_id)
    if error is not None:
        return error
    try:
        o=svc.change_order(request.user,org,order_id,body(request)) if request.method=="POST" else svc.get_order(request.user,org,order_id)
        return JsonResponse(svc.detail(o))
    except (PermissionDenied,ValidationError,IntegrityError,Order.DoesNotExist) as exc:
        return failure(exc)


@never_cache
@csrf_protect
@require_http_methods(["GET","POST"])
def delivery(request,organization_id,order_id):
    from . import delivery as svc_delivery
    org,error=scoped(request,organization_id)
    if error is not None:
        return error
    try:
        result=svc_delivery.change(request.user,org,order_id,body(request)) if request.method=="POST" else svc_delivery.options(request.user,org,order_id)
        return JsonResponse(result)
    except (PermissionDenied,ValidationError,IntegrityError,Order.DoesNotExist) as exc:
        return failure(exc)
