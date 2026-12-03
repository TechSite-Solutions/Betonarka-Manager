from django.core.exceptions import PermissionDenied,ValidationError
from django.db import IntegrityError,transaction
from django.http import JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_http_methods,require_GET
from core.admin_views import scoped,body,fail
from core.services import require_plant_access
from core.models import Organization
from catalog.models import Product
from catalog.views import page_number
from .models import Storage
from . import services as svc

def failure(exc):
    if isinstance(exc,Storage.DoesNotExist):
        return JsonResponse({"error":"Sklad nenalezen."},status=404)
    return fail(exc)

@never_cache
@require_GET
def products(request,organization_id,plant_id):
    org,error=scoped(request,organization_id)
    if error is not None:
        return error
    try:
        svc.authorize(request.user,org,"inventory.manage")
        require_plant_access(request.user,org,plant_id)
        page=page_number(request)
        rows=Product.objects.filter(organization=org,active=True,category__in=["material","precast"],unit__in=["kg","t","m3","ks","prms"])
        q=request.GET.get("q","").strip()[:200]
        if q:
            from django.db.models import Q
            rows=rows.filter(Q(name__icontains=q)|Q(sku__icontains=q))
        data=list(rows[(page-1)*50:page*50+1])
        return JsonResponse({"products":[{"id":str(p.pk),"name":p.name,"sku":p.sku,"unit":p.unit} for p in data[:50]],"has_next":len(data)>50})
    except (PermissionDenied,ValidationError) as exc:
        return failure(exc)

@never_cache
@csrf_protect
@require_http_methods(["GET","POST"])
def storages(request,organization_id,plant_id):
    org,error=scoped(request,organization_id)
    if error is not None:
        return error
    try:
        svc.authorize(request.user,org)
        plant=require_plant_access(request.user,org,plant_id)
        if request.method=="POST":
            return JsonResponse(svc.summary(svc.create_storage(request.user,org,plant_id,body(request))),status=201)
        page=page_number(request)
        rows=list(svc.rows(plant)[(page-1)*50:page*50+1])
        return JsonResponse({"storages":[svc.summary(s) for s in rows[:50]],"has_next":len(rows)>50})
    except (PermissionDenied,ValidationError,IntegrityError) as exc:
        return failure(exc)

@never_cache
@csrf_protect
@require_http_methods(["GET","POST"])
def movements(request,organization_id,plant_id,storage_id):
    org,error=scoped(request,organization_id)
    if error is not None:
        return error
    try:
        svc.authorize(request.user,org)
        plant=require_plant_access(request.user,org,plant_id)
        storage=svc.get_storage(plant,storage_id)
        if request.method=="POST":
            m=svc.post_movement(request.user,org,plant_id,storage_id,body(request))
            return JsonResponse(svc.movement_json(m),status=201)
        page=page_number(request)
        records=list(storage.movements.select_related("author")[(page-1)*50:page*50+1])
        return JsonResponse({"storage":svc.summary(storage),"movements":[svc.movement_json(m) for m in records[:50]],"has_next":len(records)>50})
    except (PermissionDenied,ValidationError,IntegrityError,Storage.DoesNotExist) as exc:
        return failure(exc)

@never_cache
@require_GET
def overview(request,organization_id,plant_id):
    """One plant warehouse: group by SKU without merging unlike units or ledgers."""
    org,error=scoped(request,organization_id)
    if error is not None:
        return error
    try:
        from production.jobs import availability,serialize_availability
        from django.db.models import Q
        from decimal import Decimal
        with transaction.atomic():
            org=Organization.objects.select_for_update().get(pk=org.pk)
            svc.authorize(request.user,org)
            plant=require_plant_access(request.user,org,plant_id)
            page=page_number(request)
            products=Product.objects.filter(organization=org,storages__plant=plant).distinct().order_by("sku","id")
            q=request.GET.get("q","").strip()[:200]
            if q:
                products=products.filter(Q(name__icontains=q)|Q(sku__icontains=q))
            ids=list(products.values_list("pk",flat=True)[(page-1)*50:page*50+1])
            selected=ids[:50]
            values=serialize_availability(availability(plant,selected))
            places={str(pid):[] for pid in selected}
            records=list(svc.rows(plant).filter(product_id__in=selected)[:2001])
            if len(records)>2000:
                raise ValidationError("Příliš mnoho míst u vybraných materiálů. Upřesněte vyhledávání.")
            for row in records:
                places[str(row.product_id)].append(svc.summary(row))
            for v in values:
                group=places[v["product_id"]]
                capacity_complete=bool(group) and all(p["capacity"] is not None for p in group)
                free_complete=capacity_complete and all(p["balance"] is not None for p in group)
                v["capacity"]=svc.fmt(sum((Decimal(p["capacity"]) for p in group),Decimal("0"))) if capacity_complete else None
                v["free_capacity"]=svc.fmt(sum((Decimal(p["free"]) for p in group),Decimal("0"))) if free_complete else None
                v["known_over_capacity"]=svc.fmt(sum((Decimal(p["over"]) for p in group if p["over"] is not None),Decimal("0")))
                v["product_active"]=all(p["product_active"] for p in group)
                v["places"]=group
            return JsonResponse({"plant_id":str(plant.pk),"plant_name":plant.name,"materials":values,"has_next":len(ids)>50})
    except (PermissionDenied,ValidationError) as exc:
        return failure(exc)
