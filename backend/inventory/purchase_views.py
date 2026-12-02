from django.core.exceptions import PermissionDenied,ValidationError
from django.db import IntegrityError
from django.db.models import Q
from django.http import JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_http_methods,require_POST,require_GET
from core.admin_views import scoped,body,fail
from core.services import require_plant_access
from catalog.views import page_number
from .models import Supplier,Storage,PurchaseReceipt
from . import purchases as svc

def failure(exc):
    if isinstance(exc,(Supplier.DoesNotExist,Storage.DoesNotExist,PurchaseReceipt.DoesNotExist)):
        return JsonResponse({"error":"Dodavatel nebo místo nenalezeno."},status=404)
    return fail(exc)

@never_cache
@csrf_protect
@require_http_methods(["GET","POST"])
def suppliers(request,organization_id,plant_id):
    org,error=scoped(request,organization_id)
    if error is not None:
        return error
    try:
        svc.authorize(request.user,org,"inventory.purchase.view")
        plant=require_plant_access(request.user,org,plant_id)
        if request.method=="POST":
            return JsonResponse(svc.supplier_json(svc.save_supplier(request.user,org,plant_id,body(request))),status=201)
        rows=Supplier.objects.filter(plant=plant)
        if request.GET.get("archived")!="1":
            rows=rows.filter(active=True)
        q=request.GET.get("q","").strip()[:200]
        if q:
            rows=rows.filter(Q(name__icontains=q)|Q(ico__icontains=q))
        page=page_number(request)
        records=list(rows[(page-1)*50:page*50+1])
        return JsonResponse({"suppliers":[svc.supplier_json(s) for s in records[:50]],"has_next":len(records)>50})
    except (PermissionDenied,ValidationError,IntegrityError) as exc:
        return failure(exc)

@never_cache
@csrf_protect
@require_POST
def supplier(request,organization_id,plant_id,supplier_id):
    org,error=scoped(request,organization_id)
    if error is not None:
        return error
    try:
        svc.authorize(request.user,org,"inventory.purchase.view")
        return JsonResponse(svc.supplier_json(svc.save_supplier(request.user,org,plant_id,body(request),supplier_id)))
    except (PermissionDenied,ValidationError,IntegrityError,Supplier.DoesNotExist) as exc:
        return failure(exc)

@never_cache
@csrf_protect
@require_http_methods(["GET","POST"])
def receipts(request,organization_id,plant_id):
    org,error=scoped(request,organization_id)
    if error is not None:
        return error
    try:
        svc.authorize(request.user,org,"inventory.purchase.view")
        plant=require_plant_access(request.user,org,plant_id)
        if request.method=="POST":
            return JsonResponse(svc.receipt_json(svc.receive(request.user,org,plant_id,body(request))),status=201)
        rows=svc.receipt_rows(plant)
        q=request.GET.get("q","").strip()[:200]
        if q:
            rows=rows.filter(Q(document__icontains=q)|Q(movement__storage__product__name__icontains=q)|Q(movement__storage__product__sku__icontains=q)|Q(supplier_snapshot__name__icontains=q))
        page=page_number(request)
        records=list(rows[(page-1)*50:page*50+1])
        return JsonResponse({"receipts":[svc.receipt_json(r) for r in records[:50]],"has_next":len(records)>50})
    except (PermissionDenied,ValidationError,IntegrityError,Supplier.DoesNotExist,Storage.DoesNotExist) as exc:
        return failure(exc)


@never_cache
@require_GET
def receipt_review(request,organization_id,plant_id,receipt_id):
    org,error=scoped(request,organization_id)
    if error is not None:
        return error
    try:
        return JsonResponse(svc.receipt_review(request.user,org,plant_id,receipt_id,page_number(request)))
    except (PermissionDenied,ValidationError,PurchaseReceipt.DoesNotExist,Storage.DoesNotExist) as exc:
        return failure(exc)


@never_cache
@csrf_protect
@require_http_methods(["GET","POST"])
def correction_evidence(request,organization_id,plant_id,receipt_id):
    from .purchase_corrections import evidence,serialize
    org,error=scoped(request,organization_id)
    if error is not None:
        return error
    try:
        row,created=evidence(request.user,org,plant_id,receipt_id,body(request) if request.method=="POST" else None)
        return JsonResponse({"evidence":serialize(row)},status=201 if created else 200)
    except (PermissionDenied,ValidationError,IntegrityError,PurchaseReceipt.DoesNotExist) as exc:
        return failure(exc)
