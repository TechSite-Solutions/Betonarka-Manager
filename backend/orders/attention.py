"""Read-only dispatcher reminders for due orders without recorded work."""
from zoneinfo import ZoneInfo

from django.core.exceptions import PermissionDenied, ValidationError
from django.db.models import Exists, OuterRef
from django.http import JsonResponse
from django.utils.timezone import now
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET

from core.admin_views import fail, scoped
from core.models import ModuleState
from core.services import require_plant_access
from production.models import ProductionBatch
from transport.models import Trip
from .models import Order
from .services import rows

MAX_REMINDERS = 50


def with_work_started(queryset):
    return queryset.annotate(
        has_departed=Exists(Trip.objects.filter(
            order_id=OuterRef("pk"), cancelled=False, departed_at__isnull=False,
        )),
        has_batch=Exists(ProductionBatch.objects.filter(
            job__order_id=OuterRef("pk"), void_record__isnull=True,
        )),
    )


@never_cache
@require_GET
def reminders(request, organization_id, plant_id):
    organization, error = scoped(request, organization_id)
    if error is not None:
        return error
    try:
        permitted = rows(request.user, organization)
        if not ModuleState.objects.filter(organization=organization, key="dispatch", enabled=True).exists():
            raise PermissionDenied("Modul Dispečink není zapnutý.")
        plant = require_plant_access(request.user, organization, plant_id)
        overdue = with_work_started(permitted.filter(plant=plant, scheduled_at__lte=now()).exclude(
            status=Order.Status.CANCELLED,
        )).filter(has_departed=False, has_batch=False)
        zone = ZoneInfo(plant.timezone)
        return JsonResponse({
            "plant_id": str(plant.pk),
            "count": overdue.count(),
            "orders": [
                {
                    "id": str(order.pk), "customer_name": order.calculation.snapshot["customer_name"],
                    "scheduled_local": order.scheduled_at.astimezone(zone).strftime("%Y-%m-%dT%H:%M"),
                }
                for order in overdue.order_by("scheduled_at", "id")[:MAX_REMINDERS]
            ],
        })
    except (PermissionDenied, ValidationError) as exc:
        return fail(exc)
