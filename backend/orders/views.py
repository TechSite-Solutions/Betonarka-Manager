from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError
from django.http import JsonResponse
from django.db.models import Q
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_http_methods
from core.admin_views import scoped, body, fail
from catalog.calculation import uuid_value
from catalog.views import page_number
from crm.models import Customer
from catalog.models import Product
from .models import Order
from . import services as svc

def failure(exc):
    if isinstance(exc,(Order.DoesNotExist, Customer.DoesNotExist, Product.DoesNotExist)):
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
            data=body(request)
            if "dispatch" in data:
                row,created=svc.create_dispatch_order(request.user,org,data)
                return JsonResponse(svc.detail(row),status=201 if created else 200)
            return JsonResponse(svc.detail(svc.create_order(request.user,org,data)),status=201)
        rows=svc.rows(request.user,org)
        if request.GET.get("plant"):
            rows=rows.filter(plant_id=uuid_value(request.GET["plant"]))
        if request.GET.get("status"):
            status=request.GET["status"]
            if status not in Order.Status.values:
                raise ValidationError("Neplatný stav.")
            rows=rows.filter(status=status)
        query=request.GET.get("q","").strip()[:200]
        if query:
            rows=rows.filter(Q(calculation__snapshot__customer_name__icontains=query) |
                Q(calculation__snapshot__lines__icontains=query) | Q(delivery__address__icontains=query) |
                Q(delivery__contact_name__icontains=query) | Q(delivery__phone__icontains=query) |
                Q(delivery__email__icontains=query) | Q(delivery__notes__icontains=query))
        page=page_number(request)
        records=list(rows[(page-1)*50:page*50+1])
        return JsonResponse({"orders":[svc.listing_summary(o) for o in records[:50]],"page":page,"has_next":len(records)>50})
    except (PermissionDenied,ValidationError,IntegrityError,Order.DoesNotExist,Customer.DoesNotExist,Product.DoesNotExist) as exc:
        return failure(exc)

@never_cache
@csrf_protect
@require_http_methods(["GET","POST"])
def order(request,organization_id,order_id):
    org,error=scoped(request,organization_id)
    if error is not None:
        return error
    try:
        if request.method=="POST":
            data=body(request)
            action=data.get("action")
            if action=="confirm_pump":
                change=svc.confirm_pump
            elif action=="edit":
                change=svc.edit_order
            else:
                change=svc.change_order
            o=change(request.user,org,order_id,data)
        else:
            o=svc.get_order(request.user,org,order_id)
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
