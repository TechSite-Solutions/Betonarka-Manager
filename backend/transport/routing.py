"""Authorized, non-persistent route estimates for a selected order."""
from datetime import timedelta
from zoneinfo import ZoneInfo
from django.core.exceptions import PermissionDenied,ValidationError
from django.http import JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_POST
from core.admin_views import scoped,body,fail
from core.services import require_plant_access,require
from core import throttle
from crm.services import text_field
from catalog.calculation import uuid_value
from orders.models import Order
from orders.services import get_order,schedule
from .services import authorize
from . import mapy

def minutes(data,key):
    v=data.get(key)
    if type(v) is not int or not 0<=v<=240:
        raise ValidationError("Čas musí být celé číslo od 0 do 240 minut.")
    return v

def estimate(plant,data):
    origin=mapy.point(data.get("origin"))
    target=mapy.point(data.get("target"))
    start=schedule(data.get("starts_local"),plant)
    zone=ZoneInfo(plant.timezone)
    loading,unloading,cleaning,buffer=[minutes(data,k) for k in ("loading","unloading","cleaning","buffer")]
    traffic=data.get("traffic",False)
    if type(traffic) is not bool:
        raise ValidationError("Neplatný režim dopravy.")
    def local(value):
        return value.astimezone(zone).strftime("%Y-%m-%dT%H:%M:%S")
    departure=start+timedelta(minutes=loading)
    outbound=mapy.leg(origin,target,local(departure),traffic)
    arrival=departure+timedelta(seconds=outbound["duration"])
    back_departure=arrival+timedelta(minutes=unloading)
    inbound=mapy.leg(target,origin,local(back_departure),traffic)
    finish=back_departure+timedelta(seconds=inbound["duration"],minutes=cleaning+buffer)
    return {"outbound":outbound,"inbound":inbound,"arrival":local(arrival),
        "available":local(finish),"total_seconds":int((finish-start).total_seconds()),
        "restricted":outbound["restricted"] or inbound["restricted"],"profile":"car",
        "traffic":traffic}

@never_cache
@csrf_protect
@require_POST
def route_preview(request,organization_id,plant_id):
    org,error=scoped(request,organization_id)
    if error is not None:
        return error
    try:
        authorize(request.user,org,"transport.plan")
        require(request.user,org,"orders.view")
        require(request.user,org,"orders.plan")
        plant=require_plant_access(request.user,org,plant_id)
        data=body(request)
        order=get_order(request.user,org,uuid_value(data.get("order_id")))
        if order.plant_id!=plant.pk:
            raise Order.DoesNotExist()
        if order.status!=Order.Status.PLANNED:
            raise ValidationError("Vyberte naplánovanou objednávku.")
        action=data.get("action")
        if action=="status":
            return JsonResponse({"configured":mapy.configured(),"destination":order.delivery.get("address","")})
        if action not in ("search","estimate"):
            raise ValidationError("Neplatná operace.")
        if data.get("consent") is not True:
            raise ValidationError("Potvrďte předání adresy nebo souřadnic poskytovateli map.")
        if not mapy.configured():
            return JsonResponse({"error":"Mapy.com nejsou nakonfigurovány."},status=503)
        if not throttle.allow(request,"route-preview",str(request.user.pk)):
            return throttle.blocked()
        if action=="search":
            origin=text_field(data,"origin_address",500,True)
            destination=text_field(order.delivery,"address",500,True)
            return JsonResponse({"origins":mapy.geocode(origin),"targets":mapy.geocode(destination)})
        return JsonResponse(estimate(plant,data))
    except Order.DoesNotExist:
        return JsonResponse({"error":"Objednávka nenalezena."},status=404)
    except mapy.ProviderUnavailable:
        return JsonResponse({"error":"Mapový poskytovatel není dostupný. Zkuste to později nebo zadejte čas ručně."},status=502)
    except (PermissionDenied,ValidationError) as exc:
        return fail(exc)
