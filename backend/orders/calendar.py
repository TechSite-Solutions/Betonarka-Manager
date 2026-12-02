"""Read-only weekly dispatch projection from scoped orders. No capacity reservation."""
import re
from datetime import date, timedelta
from decimal import Decimal
from django.core.exceptions import PermissionDenied, ValidationError
from django.http import JsonResponse
from django.db.models import Prefetch
from transport.models import Trip
from transport.progress import progress
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET
from core.admin_views import scoped, fail
from core.models import ModuleState
from core.services import require_plant_access
from catalog.calculation import uuid_value
from .models import Order
from .services import rows, schedule

MAX_ORDERS = 1000

def volume(value):
    return format(value, ".3f")

def weekly(actor,org,plant_id,week):
    # rows() enforces orders.view, organization membership and order module.
    queryset=rows(actor,org)
    if not ModuleState.objects.filter(organization=org,key="dispatch",enabled=True).exists():
        raise PermissionDenied("Modul Dispečink není zapnutý.")
    plant=require_plant_access(actor,org,uuid_value(plant_id))
    try:
        if not isinstance(week,str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}",week):
            raise ValueError()
        start=date.fromisoformat(week)
        if start.weekday()!=0 or not 1900<=start.year<=2199:
            raise ValueError()
        end=start+timedelta(days=7)
    except (ValueError,OverflowError) as exc:
        raise ValidationError("Vyberte pondělí platného týdne.") from exc
    lower=schedule(start.isoformat()+"T00:00",plant)
    upper=schedule(end.isoformat()+"T00:00",plant)
    records=list(queryset.filter(plant=plant,scheduled_at__gte=lower,scheduled_at__lt=upper).prefetch_related(Prefetch("trips",queryset=Trip.objects.filter(cancelled=False),to_attr="fulfillment_trips"))[:MAX_ORDERS+1])
    if len(records)>MAX_ORDERS:
        raise ValidationError("Týden obsahuje více než 1000 objednávek. Použijte seznam objednávek.")
    from zoneinfo import ZoneInfo
    zone=ZoneInfo(plant.timezone)
    days={}
    for i in range(7):
        key=(start+timedelta(days=i)).isoformat()
        days[key]={"date":key,"orders":[],"planned":Decimal("0"),"draft":Decimal("0"),"unclassified":0}
    for o in records:
        local=o.scheduled_at.astimezone(zone)
        day=days[local.date().isoformat()]
        snap=o.calculation.snapshot
        items=[]
        concrete=Decimal("0")
        unknown=False
        for line in snap["lines"]:
            items.append({"name":line["name"],"quantity":line["quantity"],"unit":line["unit"],
                "category":line.get("category")})
            if line["unit"]=="m3":
                if line.get("category")=="concrete":
                    concrete+=Decimal(line["quantity"])
                elif not line.get("category"):
                    unknown=True
        if o.status in (Order.Status.PLANNED,Order.Status.DRAFT):
            day[o.status]+=concrete
            day["unclassified"]+=int(unknown)
        day["orders"].append({"id":str(o.pk),"version":o.version,"status":o.status,
            "scheduled_local":local.strftime("%Y-%m-%dT%H:%M"),"customer_name":snap["customer_name"],
            "customer_code":snap["customer_code"],"items":items,"concrete_m3":volume(concrete),
            "unclassified":unknown,"confirmed_at":o.confirmed_at.isoformat() if o.confirmed_at else None,"fulfillment":progress(o,o.fulfillment_trips)})
    for day in days.values():
        day["planned_m3"]=volume(day.pop("planned"))
        day["draft_m3"]=volume(day.pop("draft"))
    return {"plant_id":str(plant.pk),"plant_name":plant.name,"timezone":plant.timezone,
        "week":start.isoformat(),"days":list(days.values()),"count":len(records)}

@never_cache
@require_GET
def calendar(request,organization_id):
    org,error=scoped(request,organization_id)
    if error is not None:
        return error
    try:
        return JsonResponse(weekly(request.user,org,request.GET.get("plant"),request.GET.get("week")))
    except (PermissionDenied,ValidationError) as exc:
        return fail(exc)
