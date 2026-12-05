"""Read-only daily, weekly and monthly dispatch projections. No capacity reservation."""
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
from django.utils.timezone import now
from core.admin_views import scoped, fail
from core.models import ModuleState
from core.services import has_permission, require_plant_access
from crm.models import PaymentStatusSnapshot
from catalog.calculation import uuid_value
from .attention import with_work_started
from .models import Order
from .services import pump_status, rows, schedule

MAX_ORDERS = 1000
MAX_MONTH_ORDERS = 10000

def volume(value):
    return format(value, ".3f")

def projection(actor,org,plant_id,anchor,view,*,include_payment=True):
    # rows() enforces orders.view, organization membership and order module.
    queryset=rows(actor,org)
    if not ModuleState.objects.filter(organization=org,key="dispatch",enabled=True).exists():
        raise PermissionDenied("Modul Dispečink není zapnutý.")
    plant=require_plant_access(actor,org,uuid_value(plant_id))
    try:
        if view not in ("day","week","month") or not isinstance(anchor,str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}",anchor):
            raise ValueError()
        start=date.fromisoformat(anchor)
        if not 1900<=start.year<=2199:
            raise ValueError()
        if view=="week":
            if start.weekday()!=0:
                raise ValueError()
            end=start+timedelta(days=7)
        elif view=="month":
            if start.day!=1:
                raise ValueError()
            end=date(start.year+(start.month==12),start.month%12+1,1)
        else:
            end=start+timedelta(days=1)
    except (ValueError,OverflowError) as exc:
        raise ValidationError("Neplatné období plánu. Týden začíná v pondělí, měsíc prvním dnem.") from exc
    lower=schedule(start.isoformat()+"T00:00",plant)
    upper=schedule(end.isoformat()+"T00:00",plant)
    selected=queryset.filter(plant=plant,scheduled_at__gte=lower,scheduled_at__lt=upper).order_by("scheduled_at","id")
    detailed=view!="month"
    checked_at=now()
    limit=MAX_ORDERS if detailed else MAX_MONTH_ORDERS
    payment_snapshot = None
    if (include_payment and detailed and has_permission(actor,org,"crm.view")
            and has_permission(actor,org,"crm.terms.view")
            and ModuleState.objects.filter(organization=org,key="crm",enabled=True).exists()):
        payment_snapshot=PaymentStatusSnapshot.objects.filter(organization=org).first()
    if detailed:
        selected=with_work_started(selected).prefetch_related(Prefetch("trips",queryset=Trip.objects.filter(cancelled=False),to_attr="fulfillment_trips"))
    records=list(selected[:limit+1])
    if len(records)>limit:
        raise ValidationError("Období obsahuje příliš mnoho objednávek. Zvolte kratší období nebo seznam objednávek.")
    from zoneinfo import ZoneInfo
    zone=ZoneInfo(plant.timezone)
    days={}
    for i in range((end-start).days):
        key=(start+timedelta(days=i)).isoformat()
        days[key]={"date":key,"orders":[],"planned":Decimal("0"),"draft":Decimal("0"),"unclassified":0,"order_counts":{"draft":0,"planned":0,"cancelled":0}}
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
        day["order_counts"][o.status]+=1
        if detailed:
            payment_status=payment_snapshot.statuses.get(str(o.calculation.customer_id)) if payment_snapshot else None
            day["orders"].append({"id":str(o.pk),"version":o.version,"status":o.status,
                "scheduled_local":local.strftime("%Y-%m-%dT%H:%M"),"customer_name":snap["customer_name"],
                "customer_code":snap["customer_code"],"items":items,"concrete_m3":volume(concrete),
                "phone":o.delivery.get("phone") or "", "fraction":o.delivery.get("fraction") or "",
                "total":snap.get("total"), "winter_mix":o.delivery.get("winter_mix") is True,
                **({"payment_status":payment_status,"payment_as_of":payment_snapshot.as_of.isoformat()} if payment_status else {}),
                "pump_type":o.delivery.get("pump_type"),"pump_length":o.delivery.get("pump_length"),
                "pump_confirmation":pump_status(o),
                "due_unstarted":o.status!=Order.Status.CANCELLED and o.scheduled_at<=checked_at and not (o.has_departed or o.has_batch),
                "unclassified":unknown,"confirmed_at":o.confirmed_at.isoformat() if o.confirmed_at else None,"fulfillment":progress(o,o.fulfillment_trips)})
    for day in days.values():
        day["planned_m3"]=volume(day.pop("planned"))
        day["draft_m3"]=volume(day.pop("draft"))
        if not detailed:
            del day["orders"]
    return {"plant_id":str(plant.pk),"plant_name":plant.name,"timezone":plant.timezone,
        "view":view,"start":start.isoformat(),"until_exclusive":end.isoformat(),
        "days":list(days.values()),"count":len(records)}

def weekly(actor,org,plant_id,week):
    result=projection(actor,org,plant_id,week,"week")
    result["week"]=result.pop("start")
    del result["view"],result["until_exclusive"]
    for day in result["days"]:
        del day["order_counts"]
    return result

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

@never_cache
@require_GET
def period_calendar(request,organization_id):
    org,error=scoped(request,organization_id)
    if error is not None:
        return error
    try:
        return JsonResponse(projection(request.user,org,request.GET.get("plant"),
            request.GET.get("date"),request.GET.get("view")))
    except (PermissionDenied,ValidationError) as exc:
        return fail(exc)
