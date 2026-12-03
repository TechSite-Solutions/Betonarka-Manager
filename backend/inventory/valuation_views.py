from django.core.exceptions import PermissionDenied,ValidationError
from django.db import transaction
from django.db.models import Q
from django.http import JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_GET,require_POST
from core.admin_views import scoped,body,fail
from core.models import Organization
from core.services import require_plant_access
from catalog.models import Product
from catalog.views import page_number
from .services import authorize
from . import valuation as svc

@never_cache
@require_GET
def overview(request,organization_id,plant_id):
    org,error=scoped(request,organization_id)
    if error is not None:
        return error
    try:
        with transaction.atomic():
            org=Organization.objects.select_for_update().get(pk=org.pk)
            authorize(request.user,org,"inventory.valuation.view")
            plant=require_plant_access(request.user,org,plant_id)
            products=Product.objects.filter(organization=org,storages__plant=plant).distinct().order_by("sku","id")
            q=request.GET.get("q","").strip()[:200]
            if q:
                products=products.filter(Q(name__icontains=q)|Q(sku__icontains=q))
            page=page_number(request)
            records=list(products[(page-1)*50:page*50+1])
            data=[{"product_id":str(p.pk),"name":p.name,"sku":p.sku,"unit":p.unit,
                **svc.serialize(svc.latest(plant,p.pk),svc.pool(plant,p.pk))} for p in records[:50]]
            return JsonResponse({"materials":data,"has_next":len(records)>50,"currency":"CZK"})
    except (PermissionDenied,ValidationError) as exc:
        return fail(exc)

@never_cache
@csrf_protect
@require_POST
def checkpoint(request,organization_id,plant_id,product_id):
    org,error=scoped(request,organization_id)
    if error is not None:
        return error
    try:
        return JsonResponse(svc.checkpoint(request.user,org,plant_id,product_id,body(request)),status=201)
    except (PermissionDenied,ValidationError) as exc:
        return fail(exc)
