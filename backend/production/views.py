from django.core.exceptions import PermissionDenied,ValidationError
from django.db import IntegrityError
from django.http import JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_http_methods,require_GET
from django.db.models import Q
from core.admin_views import scoped,body,fail
from core.services import require_plant_access
from catalog.calculation import uuid_value
from catalog.models import Product
from catalog.views import page_number
from .models import RecipeRevision
from . import services as svc

@never_cache
@require_GET
def products(request,organization_id,plant_id):
    org,error=scoped(request,organization_id)
    if error is not None:
        return error
    try:
        svc.authorize(request.user,org)
        require_plant_access(request.user,org,plant_id)
        kind=request.GET.get("kind","output")
        rows=svc.products(org,kind)
        q=request.GET.get("q","").strip()[:200]
        if q:
            rows=rows.filter(Q(name__icontains=q)|Q(sku__icontains=q))
        page=page_number(request)
        records=list(rows[(page-1)*50:page*50+1])
        return JsonResponse({"products":[{"id":str(p.pk),"name":p.name,"sku":p.sku,"unit":p.unit} for p in records[:50]],"has_next":len(records)>50})
    except (PermissionDenied,ValidationError) as exc:
        return fail(exc)

@never_cache
@csrf_protect
@require_http_methods(["GET","POST"])
def recipes(request,organization_id,plant_id,product_id):
    org,error=scoped(request,organization_id)
    if error is not None:
        return error
    try:
        svc.authorize(request.user,org)
        plant=require_plant_access(request.user,org,plant_id)
        p=Product.objects.filter(organization=org,pk=product_id).first()
        if p is None:
            return JsonResponse({"error":"Produkt nenalezen."},status=404)
        if request.method=="POST":
            data=body(request)
            data["product_id"]=str(product_id)
            return JsonResponse(svc.serialize(svc.revise(request.user,org,plant_id,data)),status=201)
        rows=RecipeRevision.objects.filter(plant=plant,product=p).select_related("product","author")
        page=page_number(request)
        records=list(rows[(page-1)*25:page*25+1])
        current=rows.first()
        return JsonResponse({"current":svc.serialize(current) if current else None,
            "history":[svc.serialize(r) for r in records[:25]],"has_next":len(records)>25})
    except (PermissionDenied,ValidationError,IntegrityError) as exc:
        return fail(exc)

@never_cache
@require_GET
def demand(request,organization_id,plant_id):
    org,error=scoped(request,organization_id)
    if error is not None:
        return error
    try:
        try:
            days=int(request.GET.get("days","7"))
        except ValueError:
            raise ValidationError("Neplatná délka období.")
        return JsonResponse(svc.demand(request.user,org,plant_id,request.GET.get("from"),days))
    except (PermissionDenied,ValidationError) as exc:
        return fail(exc)

@never_cache
@csrf_protect
@require_http_methods(["POST"])
def cost_estimate(request,organization_id,plant_id,product_id):
    from .costs import estimate
    org,error=scoped(request,organization_id)
    if error is not None:
        return error
    try:
        return JsonResponse(estimate(request.user,org,plant_id,product_id,body(request)))
    except (PermissionDenied,ValidationError) as exc:
        return fail(exc)

@never_cache
@require_GET
def zeman_history(request, organization_id, plant_id):
    from .zeman import overview

    org, error = scoped(request, organization_id)
    if error is not None:
        return error
    try:
        svc.authorize(request.user, org)
        plant = require_plant_access(request.user, org, plant_id)
        return JsonResponse(overview(request.user, plant, request.GET.get("year")))
    except (PermissionDenied, ValidationError) as exc:
        return fail(exc)
