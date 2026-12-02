"""Record measured concrete waste evidence; no inventory or cost posting."""
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Q
from core.models import Organization
from core.services import _audit
from catalog.calculation import uuid_value
from crm.services import text_field
from inventory.services import number
from .services import authorize
from .jobs import access,fmt
from .batches import get_job,batch_rows
from .models import ProductionBatch,BatchWasteObservation

@transaction.atomic
def observe(actor,org,plant_id,job_id,batch_id,data):
    org=Organization.objects.select_for_update().get(pk=org.pk)
    plant=access(actor,org,plant_id)
    authorize(actor,org,"production.waste.record")
    job=get_job(plant,job_id)
    batch=batch_rows(job).filter(pk=batch_id,plant=plant).first()
    if batch is None:
        raise ProductionBatch.DoesNotExist()
    version=data.get("version")
    if type(version) is not int or version<1 or data.get("confirm_measured") is not True:
        raise ValidationError("Potvrďte skutečně změřený odpad betonu.")
    quantity=number(data.get("quantity_m3"))
    reference=text_field(data,"reference",80,True).upper()
    if len(reference)>80:
        raise ValidationError("Číslo dokladu je příliš dlouhé.")
    reason=text_field(data,"reason",500,True)
    request_id=uuid_value(data.get("request_id"))
    existing=getattr(batch,"waste_observation",None)
    if existing is not None:
        if (existing.author_id==actor.pk and existing.expected_version==version and existing.request_id==request_id
            and existing.quantity_m3==quantity and existing.reference==reference and existing.reason==reason):
            return batch
        raise ValidationError("Dávka již má záznam odpadu. Je nutné samostatné vypořádání.")
    if job.version!=version or job.cancelled or job.order.status!="planned" or job.order.confirmed_at is not None or job.order.trips.filter(departed_at__isnull=False).exists():
        raise ValidationError("Úkol byl změněn nebo objednávka již byla potvrzena či vypravena.")
    if getattr(batch,"void_record",None) is not None or quantity>batch.quantity_m3:
        raise ValidationError("Odpad nesmí překročit skutečně vyrobený objem platné dávky.")
    if BatchWasteObservation.objects.filter(batch__plant=plant).filter(Q(reference=reference)|Q(request_id=request_id)).exists():
        raise ValidationError("Doklad nebo identifikátor požadavku byl již použit.")
    observation=BatchWasteObservation.objects.create(batch=batch,request_id=request_id,expected_version=version,
        quantity_m3=quantity,reference=reference,reason=reason,author=actor)
    job.version+=1
    job.save(update_fields=["version"])
    _audit(org,actor,"production.batch_waste_observed",observation,
        after={"batch_id":str(batch.pk),"job_id":str(job.pk),"quantity_m3":fmt(quantity),"version":job.version},reason=reason)
    return batch_rows(job).get(pk=batch.pk)
