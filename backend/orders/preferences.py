"""Private per-user organization UI preferences; never grant access or copy order data."""
from django.core.exceptions import PermissionDenied,ValidationError
from django.db import transaction,IntegrityError
from django.http import JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_http_methods
from core.admin_views import scoped,body,fail
from core.models import Organization,ModuleState
from core.services import visible_plants,require_plant_access
from catalog.calculation import uuid_value
from .models import PlannerPreference
from .services import authorize

def access(actor,org):
    authorize(actor,org,"orders.view")
    if not ModuleState.objects.filter(organization=org,key="dispatch",enabled=True).exists():
        raise PermissionDenied("Modul Dispečink není zapnutý.")

def result(actor,org,row):
    if row is None:
        return {"mode":"week","status":"active","plant_id":None,"version":0}
    plant_id=None
    if row.plant_id and visible_plants(actor,org).filter(pk=row.plant_id).exists():
        plant_id=str(row.plant_id)
    return {"mode":row.mode,"status":row.status,"plant_id":plant_id,"version":row.version}

@transaction.atomic
def preferences(actor,org,data=None):
    org=Organization.objects.select_for_update().get(pk=org.pk)
    access(actor,org)
    row=PlannerPreference.objects.filter(organization=org,user=actor).first()
    if data is None:
        return result(actor,org,row)
    if set(data)!={"version","mode","status","plant_id"}:
        raise ValidationError("Neplatná pole nastavení plánu.")
    version=data["version"]
    if type(version) is not int or version!=(row.version if row else 0):
        raise ValidationError("Nastavení se změnilo. Načtěte je znovu.")
    mode,status=data["mode"],data["status"]
    if mode not in ("day","week","month") or status not in ("active","all","draft","planned","cancelled"):
        raise ValidationError("Neplatné nastavení plánu.")
    plant=None
    if data["plant_id"] is not None:
        plant=require_plant_access(actor,org,uuid_value(data["plant_id"]))
    if row is None:
        row=PlannerPreference.objects.create(organization=org,user=actor,plant=plant,mode=mode,status=status)
    elif (row.plant_id,row.mode,row.status)!=(plant.pk if plant else None,mode,status):
        row.plant,row.mode,row.status=plant,mode,status
        row.version+=1
        row.save(update_fields=["plant","mode","status","version","updated_at"])
    return result(actor,org,row)

@never_cache
@csrf_protect
@require_http_methods(["GET","POST"])
def view(request,organization_id):
    org,error=scoped(request,organization_id)
    if error is not None:
        return error
    try:
        return JsonResponse(preferences(request.user,org,body(request) if request.method=="POST" else None))
    except (PermissionDenied,ValidationError,IntegrityError) as exc:
        return fail(exc)
