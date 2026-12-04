from django.core.exceptions import PermissionDenied,ValidationError
from django.db import IntegrityError
from django.http import JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_http_methods
from core.admin_views import scoped,body,fail
from catalog.views import page_number
from .models import PlannerItem
from . import planner_board, planner_notes as svc

def failure(exc):
    if isinstance(exc,PlannerItem.DoesNotExist):
        return JsonResponse({"error":"Položka plánu nenalezena."},status=404)
    return fail(exc)

@never_cache
@csrf_protect
@require_http_methods(["GET","POST"])
def items(request,organization_id,plant_id):
    org,error=scoped(request,organization_id)
    if error is not None:
        return error
    try:
        if request.method=="POST":
            row,created=svc.create(request.user,org,plant_id,body(request))
            return JsonResponse(svc.serialize(row),status=201 if created else 200)
        return JsonResponse(svc.weekly(request.user,org,plant_id,request.GET.get("week"),page_number(request),
            request.GET.get("q","").strip()[:200],request.GET.get("kind","")))
    except (PermissionDenied,ValidationError,IntegrityError) as exc:
        return failure(exc)

@never_cache
@csrf_protect
@require_http_methods(["GET","POST"])
def item(request,organization_id,plant_id,item_id):
    org,error=scoped(request,organization_id)
    if error is not None:
        return error
    try:
        result=svc.change(request.user,org,plant_id,item_id,body(request)) if request.method=="POST" else svc.inspect(request.user,org,plant_id,item_id)
        return JsonResponse(result)
    except (PermissionDenied,ValidationError,IntegrityError,PlannerItem.DoesNotExist) as exc:
        return failure(exc)


@never_cache
@csrf_protect
@require_http_methods(["GET","POST"])
def board(request,organization_id,plant_id):
    org,error=scoped(request,organization_id)
    if error is not None:
        return error
    try:
        if request.method=="POST":
            result=planner_board.change(request.user,org,plant_id,body(request))
        else:
            result=planner_board.read(request.user,org,plant_id,request.GET.get("week"))
        return JsonResponse(result)
    except (PermissionDenied,ValidationError,IntegrityError) as exc:
        return failure(exc)
