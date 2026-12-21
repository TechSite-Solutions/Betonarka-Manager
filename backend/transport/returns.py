"""Measured trip return evidence; no allocation, disposition or stock posting."""
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Q,F
from core.models import Organization
from core.services import require,require_plant_access,_audit
from catalog.calculation import uuid_value
from crm.services import text_field
from .models import Trip,TripReturnObservation
from .services import authorize,trip_rows
from .execution import measured
from .progress import stage

@transaction.atomic
def observe(actor,org,plant_id,trip_id,data):
    org=Organization.objects.select_for_update().get(pk=org.pk)
    authorize(actor,org,"transport.return.record")
    require(actor,org,"orders.view")
    plant=require_plant_access(actor,org,plant_id)
    trip=trip_rows(plant).filter(pk=trip_id).first()
    if trip is None:
        raise Trip.DoesNotExist()
    version=data.get("version")
    if type(version) is not int or version<1 or data.get("confirm_measured") is not True:
        raise ValidationError("Potvrďte skutečně změřený návrat betonu.")
    quantity=measured(data,"quantity_m3",zero_allowed=True)
    reference=text_field(data,"reference",80,True).upper()
    if len(reference)>80:
        raise ValidationError("Číslo dokladu je příliš dlouhé.")
    reason=text_field(data,"reason",500,True)
    request_id=uuid_value(data.get("request_id"))
    existing=getattr(trip,"return_observation",None)
    if existing is not None:
        if (existing.author_id==actor.pk and existing.expected_version==version and existing.request_id==request_id
            and existing.quantity_m3==quantity and existing.reference==reference and existing.reason==reason):
            return trip
        raise ValidationError("Jízda již má záznam návratu betonu. Je nutné samostatné vypořádání.")
    if trip.version!=version or stage(trip)!="returned" or trip.loaded_m3 is None or trip.delivered_m3 is None:
        raise ValidationError("Jízda se změnila nebo dosud nebyl zaznamenán návrat vozidla.")
    discrepancy=trip.loaded_m3-trip.delivered_m3
    if discrepancy<=0 or quantity>discrepancy:
        raise ValidationError("Změřené množství je mimo evidovaný rozdíl. Je nutné samostatné vypořádání.")
    if TripReturnObservation.objects.filter(trip__order__plant=plant).filter(Q(reference=reference)|Q(request_id=request_id)).exists():
        raise ValidationError("Doklad nebo identifikátor požadavku byl již použit.")
    observation=TripReturnObservation.objects.create(trip=trip,expected_version=version,request_id=request_id,
        quantity_m3=quantity,discrepancy_m3=discrepancy,reference=reference,reason=reason,author=actor)
    trip.version+=1
    trip.save(update_fields=["version"])
    _audit(org,actor,"transport.trip_return_observed",observation,
        after={"trip_id":str(trip.pk),"quantity_m3":format(quantity,".3f"),"version":trip.version},reason=reason)
    return trip_rows(plant).get(pk=trip.pk)


@transaction.atomic
def review_queue(actor,org,plant_id,kind,page):
    """Plant-wide unresolved returned-trip discrepancies; never a settlement."""
    org=Organization.objects.select_for_update().get(pk=org.pk)
    authorize(actor,org,"transport.view")
    require(actor,org,"orders.view")
    plant=require_plant_access(actor,org,plant_id)
    rows=trip_rows(plant).filter(cancelled=False,returned_at__isnull=False,
        loaded_m3__isnull=False,delivered_m3__isnull=False,loaded_m3__gt=F("delivered_m3"))
    if kind=="missing":
        rows=rows.filter(return_observation__isnull=True)
    elif kind=="measured":
        rows=rows.filter(return_observation__isnull=False)
    elif kind!="all":
        raise ValidationError("Neplatný filtr návratů.")
    rows=rows.order_by("-returned_at","id")
    records=list(rows[(page-1)*50:page*50+1])
    return plant,records[:50],len(records)>50
