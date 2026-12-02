from django.core.exceptions import PermissionDenied,ValidationError
from django.db import IntegrityError,transaction
from django.db.models import F
from django.http import JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_http_methods,require_GET,require_POST
from core.admin_views import scoped,body,fail
from core.models import Organization
from catalog.views import page_number
from catalog.calculation import uuid_value
from orders.models import Order
from .models import ProductionJob,ProductionBatch
from . import jobs as svc

def failure(exc):
    if isinstance(exc,(Order.DoesNotExist,ProductionJob.DoesNotExist,ProductionBatch.DoesNotExist)):
        return JsonResponse({"error":"Výrobní úkol nebo objednávka nenalezena."},status=404)
    return fail(exc)

@never_cache
@require_GET
def availability(request,organization_id,plant_id):
    org,error=scoped(request,organization_id)
    if error is not None:
        return error
    try:
        with transaction.atomic():
            org=Organization.objects.select_for_update().get(pk=org.pk)
            plant=svc.access(request.user,org,plant_id)
            return JsonResponse({"materials":svc.serialize_availability(svc.availability(plant))})
    except (PermissionDenied,ValidationError) as exc:
        return failure(exc)

@never_cache
@require_GET
def options(request,organization_id,plant_id,order_id):
    org,error=scoped(request,organization_id)
    if error is not None:
        return error
    try:
        return JsonResponse(svc.options(request.user,org,plant_id,order_id))
    except (PermissionDenied,ValidationError,Order.DoesNotExist) as exc:
        return failure(exc)

@never_cache
@csrf_protect
@require_http_methods(["GET","POST"])
def jobs(request,organization_id,plant_id):
    org,error=scoped(request,organization_id)
    if error is not None:
        return error
    try:
        if request.method=="POST":
            return JsonResponse(svc.serialize(svc.reserve(request.user,org,plant_id,body(request))),status=201)
        plant=svc.access(request.user,org,plant_id)
        rows=svc.job_rows(plant)
        if request.GET.get("order"):
            rows=rows.filter(order_id=uuid_value(request.GET["order"]))
        if request.GET.get("active")=="1":
            rows=rows.filter(cancelled=False,closure__isnull=True,produced_m3__lt=F("quantity_m3"))
        page=page_number(request)
        records=list(rows[(page-1)*25:page*25+1])
        return JsonResponse({"jobs":[svc.serialize(j) for j in records[:25]],"has_next":len(records)>25})
    except (PermissionDenied,ValidationError,IntegrityError,Order.DoesNotExist,ProductionJob.DoesNotExist) as exc:
        return failure(exc)

@never_cache
@csrf_protect
@require_POST
def cancel(request,organization_id,plant_id,job_id):
    org,error=scoped(request,organization_id)
    if error is not None:
        return error
    try:
        return JsonResponse(svc.serialize(svc.cancel(request.user,org,plant_id,job_id,body(request))))
    except (PermissionDenied,ValidationError,IntegrityError,ProductionJob.DoesNotExist) as exc:
        return failure(exc)

@never_cache
@require_GET
def batch_options(request,organization_id,plant_id,job_id):
    from . import batches as batch_svc
    org,error=scoped(request,organization_id)
    if error is not None:
        return error
    try:
        return JsonResponse(batch_svc.input_options(request.user,org,plant_id,job_id))
    except (PermissionDenied,ValidationError,ProductionJob.DoesNotExist) as exc:
        return failure(exc)

@never_cache
@csrf_protect
@require_http_methods(["GET","POST"])
def batches(request,organization_id,plant_id,job_id):
    from . import batches as batch_svc
    org,error=scoped(request,organization_id)
    if error is not None:
        return error
    try:
        if request.method=="POST":
            return JsonResponse(batch_svc.serialize(batch_svc.record(request.user,org,plant_id,job_id,body(request))),status=201)
        plant=svc.access(request.user,org,plant_id)
        job=batch_svc.get_job(plant,job_id)
        page=page_number(request)
        records=list(batch_svc.batch_rows(job)[(page-1)*25:page*25+1])
        return JsonResponse({"batches":[batch_svc.serialize(b) for b in records[:25]],"has_next":len(records)>25})
    except (PermissionDenied,ValidationError,IntegrityError,ProductionJob.DoesNotExist) as exc:
        return failure(exc)

@never_cache
@require_GET
def actual_costs(request,organization_id,plant_id,order_id):
    from .actual_costs import order_report
    org,error=scoped(request,organization_id)
    if error is not None:
        return error
    try:
        return JsonResponse(order_report(request.user,org,plant_id,order_id))
    except (PermissionDenied,ValidationError,Order.DoesNotExist) as exc:
        return failure(exc)

@never_cache
@csrf_protect
@require_POST
def void_batch(request,organization_id,plant_id,job_id,batch_id):
    from .corrections import void_batch as correct
    from .batches import serialize
    org,error=scoped(request,organization_id)
    if error is not None:
        return error
    try:
        return JsonResponse(serialize(correct(request.user,org,plant_id,job_id,batch_id,body(request))))
    except (PermissionDenied,ValidationError,IntegrityError,ProductionJob.DoesNotExist,ProductionBatch.DoesNotExist) as exc:
        return failure(exc)

@never_cache
@csrf_protect
@require_POST
def close_partial(request,organization_id,plant_id,job_id):
    org,error=scoped(request,organization_id)
    if error is not None:
        return error
    try:
        return JsonResponse(svc.serialize(svc.close_partial(request.user,org,plant_id,job_id,body(request))))
    except (PermissionDenied,ValidationError,IntegrityError,ProductionJob.DoesNotExist) as exc:
        return failure(exc)


@never_cache
@csrf_protect
@require_POST
def observe_waste(request,organization_id,plant_id,job_id,batch_id):
    from .waste import observe
    from .batches import serialize
    org,error=scoped(request,organization_id)
    if error is not None:
        return error
    try:
        return JsonResponse(serialize(observe(request.user,org,plant_id,job_id,batch_id,body(request))))
    except (PermissionDenied,ValidationError,IntegrityError,ProductionJob.DoesNotExist,ProductionBatch.DoesNotExist) as exc:
        return failure(exc)


@never_cache
@csrf_protect
@require_http_methods(["GET","POST"])
def direct_costs(request,organization_id,plant_id,order_id):
    from . import direct_costs as costs
    org,error=scoped(request,organization_id)
    if error is not None:
        return error
    try:
        if request.method=="POST":
            row,created=costs.record(request.user,org,plant_id,order_id,body(request))
            return JsonResponse(costs.serialize(row),status=201 if created else 200)
        return JsonResponse(costs.report(request.user,org,plant_id,order_id,page_number(request)))
    except (PermissionDenied,ValidationError,IntegrityError,Order.DoesNotExist) as exc:
        return failure(exc)


@never_cache
@require_GET
def cost_review(request,organization_id,plant_id,order_id):
    from .cost_review import review
    org,error=scoped(request,organization_id)
    if error is not None:
        return error
    try:
        return JsonResponse(review(request.user,org,plant_id,order_id))
    except (PermissionDenied,ValidationError,Order.DoesNotExist) as exc:
        return failure(exc)


@never_cache
@csrf_protect
@require_POST
def allocation_preview(request,organization_id,plant_id):
    from .allocation_preview import preview
    org,error=scoped(request,organization_id)
    if error is not None:
        return error
    try:
        return JsonResponse(preview(request.user,org,plant_id,body(request)))
    except (PermissionDenied,ValidationError) as exc:
        return failure(exc)


@never_cache
@csrf_protect
@require_http_methods(["GET","POST"])
def shared_costs(request,organization_id,plant_id):
    from . import shared_costs as costs
    org,error=scoped(request,organization_id)
    if error is not None:
        return error
    try:
        if request.method=="POST":
            row,created=costs.record(request.user,org,plant_id,body(request))
            return JsonResponse(costs.serialize(row),status=201 if created else 200)
        return JsonResponse(costs.report(request.user,org,plant_id,page_number(request),
            request.GET.get("from"),request.GET.get("until_exclusive")))
    except (PermissionDenied,ValidationError,IntegrityError) as exc:
        return failure(exc)
