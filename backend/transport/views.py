from datetime import date,timedelta
from zoneinfo import ZoneInfo
from django.core.exceptions import PermissionDenied,ValidationError
from django.db import IntegrityError
from django.db.models import Sum
from decimal import Decimal
from django.http import JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_http_methods,require_POST,require_GET
from core.admin_views import scoped,body,fail
from core.services import require_plant_access,require
from orders.models import Order
from orders.services import schedule, get_order
from catalog.views import page_number
from catalog.calculation import uuid_value
from .models import Resource,Trip
from . import services as svc
from . import execution
from .progress import progress
from orders.services import detail

def failure(exc):
    if isinstance(exc,(Order.DoesNotExist,Resource.DoesNotExist,Trip.DoesNotExist)):
        return JsonResponse({"error":"Záznam nenalezen."},status=404)
    return fail(exc)

@never_cache
@csrf_protect
@require_http_methods(["GET","POST"])
def resources(request,organization_id,plant_id):
    org,error=scoped(request,organization_id)
    if error is not None:
        return error
    try:
        svc.authorize(request.user,org,"transport.view")
        plant=require_plant_access(request.user,org,plant_id)
        if request.method=="POST":
            return JsonResponse(svc.resource_json(svc.create_resource(request.user,org,str(plant_id),body(request))),status=201)
        rows=list(Resource.objects.filter(plant=plant)[:1001])
        if len(rows)>1000:
            raise ValidationError("Příliš mnoho zdrojů. Je nutné rozšířit stránkování.")
        return JsonResponse({"resources":[svc.resource_json(r) for r in rows]})
    except (PermissionDenied,ValidationError,IntegrityError,Resource.DoesNotExist) as exc:
        return failure(exc)

@never_cache
@csrf_protect
@require_POST
def resource(request,organization_id,plant_id,resource_id):
    org,error=scoped(request,organization_id)
    if error is not None:
        return error
    try:
        return JsonResponse(svc.resource_json(svc.change_resource(request.user,org,str(plant_id),str(resource_id),body(request))))
    except (PermissionDenied,ValidationError,IntegrityError,Resource.DoesNotExist) as exc:
        return failure(exc)

@never_cache
@csrf_protect
@require_http_methods(["GET","POST"])
def trips(request,organization_id,plant_id):
    org,error=scoped(request,organization_id)
    if error is not None:
        return error
    try:
        svc.authorize(request.user,org,"transport.view")
        require(request.user,org,"orders.view")
        plant=require_plant_access(request.user,org,plant_id)
        zone=ZoneInfo(plant.timezone)
        if request.method=="POST":
            return JsonResponse(svc.trip_json(svc.create_trip(request.user,org,str(plant_id),body(request)),zone),status=201)
        rows=svc.trip_rows(plant)
        totals=None
        if request.GET.get("order"):
            order=get_order(request.user,org,uuid_value(request.GET["order"]))
            if order.plant_id!=plant.pk:
                raise Order.DoesNotExist()
            rows=rows.filter(order=order)
            totals=progress(order)
        else:
            try:
                start=date.fromisoformat(request.GET.get("day",""))
                if not 1900<=start.year<=2199:
                    raise ValueError()
                end=start+timedelta(days=7)
            except (ValueError,OverflowError) as exc:
                raise ValidationError("Vyberte počáteční datum.") from exc
            rows=rows.filter(starts_at__lt=schedule(end.isoformat()+"T00:00",plant),ends_at__gt=schedule(start.isoformat()+"T00:00",plant))
        page=page_number(request)
        records=list(rows[(page-1)*50:page*50+1])
        return JsonResponse({"trips":[svc.trip_json(t,zone) for t in records[:50]],"page":page,"has_next":len(records)>50,"totals":totals})
    except (PermissionDenied,ValidationError,IntegrityError,Order.DoesNotExist,Resource.DoesNotExist) as exc:
        return failure(exc)

@never_cache
@csrf_protect
@require_POST
def edit_trip(request, organization_id, plant_id, trip_id):
    org, error = scoped(request, organization_id)
    if error is not None:
        return error
    try:
        trip = svc.edit_trip(request.user, org, plant_id, trip_id, body(request))
        return JsonResponse(svc.trip_json(trip, ZoneInfo(trip.order.plant.timezone)))
    except (PermissionDenied, ValidationError, IntegrityError, Order.DoesNotExist,
            Resource.DoesNotExist, Trip.DoesNotExist) as exc:
        return failure(exc)


@never_cache
@csrf_protect
@require_POST
def cancel(request,organization_id,plant_id,trip_id):
    org,error=scoped(request,organization_id)
    if error is not None:
        return error
    try:
        t=svc.cancel_trip(request.user,org,str(plant_id),str(trip_id),body(request))
        return JsonResponse(svc.trip_json(t,ZoneInfo(t.order.plant.timezone)))
    except (PermissionDenied,ValidationError,IntegrityError,Trip.DoesNotExist) as exc:
        return failure(exc)

@never_cache
@csrf_protect
@require_POST
def execute(request,organization_id,plant_id,trip_id):
    org,error=scoped(request,organization_id)
    if error is not None:
        return error
    try:
        t=execution.execute(request.user,org,str(plant_id),str(trip_id),body(request))
        return JsonResponse(svc.trip_json(t,ZoneInfo(t.order.plant.timezone)))
    except (PermissionDenied,ValidationError,IntegrityError,Trip.DoesNotExist) as exc:
        return failure(exc)

@never_cache
@csrf_protect
@require_POST
def confirmation(request,organization_id,order_id):
    org,error=scoped(request,organization_id)
    if error is not None:
        return error
    try:
        return JsonResponse(detail(execution.confirm_order(request.user,org,order_id,body(request))))
    except (PermissionDenied,ValidationError,IntegrityError,Order.DoesNotExist) as exc:
        return failure(exc)


@never_cache
@csrf_protect
@require_POST
def observe_return(request,organization_id,plant_id,trip_id):
    from .returns import observe
    org,error=scoped(request,organization_id)
    if error is not None:
        return error
    try:
        trip=observe(request.user,org,plant_id,trip_id,body(request))
        return JsonResponse(svc.trip_json(trip,ZoneInfo(trip.order.plant.timezone)))
    except (PermissionDenied,ValidationError,IntegrityError,Trip.DoesNotExist) as exc:
        return failure(exc)


@never_cache
@require_GET
def return_review(request,organization_id,plant_id):
    from .returns import review_queue
    org,error=scoped(request,organization_id)
    if error is not None:
        return error
    try:
        page=page_number(request)
        kind=request.GET.get("kind","all")
        plant,records,has_next=review_queue(request.user,org,plant_id,kind,page)
        zone=ZoneInfo(plant.timezone)
        return JsonResponse({"trips":[svc.trip_json(t,zone) for t in records],
            "kind":kind,"page":page,"has_next":has_next})
    except (PermissionDenied,ValidationError) as exc:
        return failure(exc)
