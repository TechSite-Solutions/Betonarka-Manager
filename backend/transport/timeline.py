"""Plant-scoped daily resource schedule: plans and observations, not availability."""
import re
from datetime import date, timedelta
from zoneinfo import ZoneInfo
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.db.models import Q
from django.http import JsonResponse
from django.utils.timezone import now as schedule_now
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET
from core.admin_views import scoped, fail
from core.models import Organization
from core.services import require, require_plant_access
from orders.services import schedule
from .models import Resource, Trip
from .services import authorize, resource_json
from .progress import stage

MAX_RESOURCES = 1000
MAX_TRIPS = 1000


@transaction.atomic
def daily(actor, org, plant_id, day):
    # All transport mutations share this organization lock. Read one coherent
    # projection, not separate paginated requests that could miss conflicts.
    org = Organization.objects.select_for_update().get(pk=org.pk)
    authorize(actor, org, "transport.view")
    require(actor, org, "orders.view")
    plant = require_plant_access(actor, org, plant_id)
    try:
        if not isinstance(day, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", day):
            raise ValueError()
        start = date.fromisoformat(day)
        if not 1900 <= start.year <= 2199:
            raise ValueError()
        end = start + timedelta(days=1)
    except (ValueError, OverflowError) as exc:
        raise ValidationError("Vyberte platný den rozpisu.") from exc
    lower = schedule(start.isoformat()+"T00:00", plant)
    upper = schedule(end.isoformat()+"T00:00", plant)
    now = schedule_now()
    zone = ZoneInfo(plant.timezone)
    resources = list(Resource.objects.filter(plant=plant)[:MAX_RESOURCES+1])
    if len(resources) > MAX_RESOURCES:
        raise ValidationError("Příliš mnoho zdrojů pro úplný rozpis.")
    plan = Q(starts_at__lt=upper, ends_at__gt=lower)
    # Open trips are shown independently of the selected date. This is a
    # current unresolved observation, never a forecast of the return time.
    open_now = Q(departed_at__lte=now, returned_at__isnull=True)
    observed = Q(pk__in=[])
    if lower < now:
        observed = Q(departed_at__lt=min(upper, now)) & (
            Q(returned_at__gt=lower) | Q(returned_at__isnull=True))
    trips = list(Trip.objects.filter(order__plant=plant, cancelled=False)
                 .filter(plan | open_now | observed).order_by("starts_at", "id")[:MAX_TRIPS+1])
    if len(trips) > MAX_TRIPS:
        raise ValidationError("Příliš mnoho jízd pro úplný denní rozpis.")
    by_id = {r.pk: {**resource_json(r), "trips": []} for r in resources}
    local = lambda value: value.astimezone(zone).isoformat() if value is not None else None
    for t in trips:
        current_open = t.departed_at is not None and t.departed_at <= now and t.returned_at is None
        actual_overlap = (lower < now and t.departed_at is not None and
            t.departed_at < min(upper, now) and (t.returned_at is None or t.returned_at > lower))
        entry = {
            "id": str(t.pk), "order_id": str(t.order_id), "stage": stage(t),
            "planned_start": local(t.starts_at), "planned_end": local(t.ends_at),
            "departed_at": local(t.departed_at), "returned_at": local(t.returned_at),
            "planned_overlap": t.starts_at < upper and t.ends_at > lower,
            "observed_overlap": actual_overlap, "open_now": current_open,
            "planned_end_passed": current_open and t.ends_at <= now,
        }
        for key in (t.mixer_id, t.driver_id, t.pump_id):
            if key is not None:
                if key not in by_id:
                    raise ValidationError("Rozpis obsahuje zdroj mimo betonárnu.")
                by_id[key]["trips"].append(entry)
    return {
        "plant_id": str(plant.pk), "day": day, "timezone": plant.timezone,
        "from": local(lower), "until_exclusive": local(upper), "as_of": local(now),
        "resources": list(by_id.values()), "trip_count": len(trips),
    }


@never_cache
@require_GET
def view(request, organization_id, plant_id):
    org, error = scoped(request, organization_id)
    if error is not None:
        return error
    try:
        return JsonResponse(daily(request.user, org, plant_id, request.GET.get("day")))
    except (PermissionDenied, ValidationError) as exc:
        return fail(exc)
