"""Read-only concrete grade demand and explicitly unattributed trip volumes."""
from decimal import Decimal
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.http import JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET
from catalog.calculation import uuid_value
from core.admin_views import scoped, fail
from core.models import Organization
from core.services import require_plant_access
from orders.models import Order
from orders.services import get_order
from .models import Trip
from .progress import progress
from .services import authorize
from .grades import grouped

MAX_TRIPS = 1000


@transaction.atomic
def review(actor, org, plant_id, order_id):
    org = Organization.objects.select_for_update().get(pk=org.pk)
    authorize(actor, org, "transport.view")
    plant = require_plant_access(actor, org, plant_id)
    order = get_order(actor, org, uuid_value(order_id))
    if order.plant_id != plant.pk:
        raise Order.DoesNotExist()
    trips = list(Trip.objects.filter(order=order, cancelled=False).order_by("id")[:MAX_TRIPS+1])
    if len(trips) > MAX_TRIPS:
        raise ValidationError("Příliš mnoho jízd pro úplný přehled druhů betonu.")
    items, incomplete, assigned, unknown = grouped(order, trips)
    grades = []
    for key, line in items.items():
        totals = progress(order, assigned[key])
        # These are quantities on trips with a planned grade, not physical grade evidence.
        known = bool(assigned[key]) or not unknown
        grades.append({
            "product_id": key, "sku": line["sku"], "name": line["name"],
            "ordered_m3": format(Decimal(line["quantity"]), ".3f"),
            "allocated_m3": totals["booked_m3"] if known else None,
            "delivered_m3": totals["delivered_m3"] if known else None,
            "remaining_m3": None if unknown or incomplete else format(Decimal(line["quantity"])-Decimal(totals["booked_m3"]), ".3f"),
        })
    totals = progress(order, unknown)
    return {
        "order_id": str(order.pk), "order_version": order.version,
        "classification_complete": not incomplete,
        "grade_allocation_supported": True,
        "grades": grades,
        "unattributed": {
            "trip_count": len(unknown), "booked_m3": totals["booked_m3"],
            "reserved_m3": totals["reserved_m3"], "loaded_m3": totals["loaded_m3"],
            "in_transit_m3": totals["in_transit_m3"], "delivered_m3": totals["delivered_m3"],
        },
    }


@never_cache
@require_GET
def view(request, organization_id, plant_id):
    org, error = scoped(request, organization_id)
    if error is not None:
        return error
    try:
        return JsonResponse(review(request.user, org, plant_id, request.GET.get("order")))
    except Order.DoesNotExist:
        return JsonResponse({"error": "Objednávka nenalezena."}, status=404)
    except (PermissionDenied, ValidationError) as exc:
        return fail(exc)
