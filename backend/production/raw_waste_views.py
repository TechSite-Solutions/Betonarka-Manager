from django.core.exceptions import PermissionDenied,ValidationError
from django.db import IntegrityError
from django.http import JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_GET,require_http_methods
from core.admin_views import scoped,body,fail
from catalog.views import page_number
from inventory.models import Storage
from . import raw_waste as svc
from .models import RawWasteObservation

@never_cache
@require_GET
def options(request,organization_id,plant_id):
    org,error=scoped(request,organization_id)
    if error is not None:
        return error
    try:
        plant=svc.access(request.user,org,plant_id,write=True)
        page=page_number(request)
        rows=list(svc.sources(plant)[(page-1)*50:page*50+1])
        return JsonResponse({"storages":[svc.serialize_source(s) for s in rows[:50]],"has_next":len(rows)>50})
    except (PermissionDenied,ValidationError) as exc:
        return fail(exc)

@never_cache
@csrf_protect
@require_http_methods(["GET","POST"])
def observations(request,organization_id,plant_id):
    org,error=scoped(request,organization_id)
    if error is not None:
        return error
    try:
        if request.method=="POST":
            w=svc.observe(request.user,org,plant_id,body(request))
            return JsonResponse(svc.serialize(w),status=200)
        plant=svc.access(request.user,org,plant_id)
        page=page_number(request)
        rows=list(svc.rows(plant)[(page-1)*50:page*50+1])
        return JsonResponse({"observations":[svc.serialize(w) for w in rows[:50]],"has_next":len(rows)>50})
    except Storage.DoesNotExist:
        return JsonResponse({"error":"Místo suroviny nenalezeno."},status=404)
    except (PermissionDenied,ValidationError,IntegrityError) as exc:
        return fail(exc)


@never_cache
@require_GET
def ledger_review(request,organization_id,plant_id,observation_id):
    org,error=scoped(request,organization_id)
    if error is not None:
        return error
    try:
        return JsonResponse(svc.ledger_review(request.user,org,plant_id,observation_id,page_number(request)))
    except (RawWasteObservation.DoesNotExist,Storage.DoesNotExist):
        return JsonResponse({"error":"Měření nebo místo suroviny nenalezeno."},status=404)
    except (PermissionDenied,ValidationError) as exc:
        return fail(exc)
