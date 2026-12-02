"""Conservative correction of a falsely recorded batch; never return actual waste."""
from uuid import uuid5
from django.core.exceptions import ValidationError
from django.db import transaction
from core.models import Organization
from core.services import _audit
from inventory.models import Movement,ValuationEvent
from inventory.valuation import pool
from inventory.services import authorize as stock_access,post_movement,get_storage,fmt
from .services import authorize
from .jobs import access
from .batches import get_job,batch_rows
from .models import BatchVoid,ProductionBatch
from crm.services import text_field

@transaction.atomic
def void_batch(actor,org,plant_id,job_id,batch_id,data):
    org=Organization.objects.select_for_update().get(pk=org.pk)
    plant=access(actor,org,plant_id)
    authorize(actor,org,"production.correct")
    stock_access(actor,org,"inventory.move")
    stock_access(actor,org,"inventory.adjust")
    job=get_job(plant,job_id)
    batch=batch_rows(job).filter(pk=batch_id,plant=plant).first()
    if batch is None:
        raise ProductionBatch.DoesNotExist()
    version=data.get("version")
    reason=text_field(data,"reason",500,True)
    if type(version) is not int or data.get("confirm_not_produced") is not True:
        raise ValidationError("Potvrďte, že dávka nebyla skutečně vyrobena.")
    existing=BatchVoid.objects.filter(batch=batch).first()
    if existing is not None:
        if existing.author_id==actor.pk and existing.expected_version==version and existing.reason==reason:
            return batch_rows(job).get(pk=batch.pk)
        raise ValidationError("Dávka již byla stornována.")
    if job.version!=version or job.cancelled or getattr(job,"closure",None) is not None or job.order.status!="planned" or job.produced_m3<batch.quantity_m3:
        raise ValidationError("Výrobní úkol se změnil. Obnovte údaje.")
    if getattr(batch,"waste_observation",None) is not None:
        raise ValidationError("Dávka obsahuje skutečný odpad. Nelze ji stornovat jako nevyrobenou.")
    if job.order.trips.filter(departed_at__isnull=False).exists():
        raise ValidationError("Objednávka již byla vypravena. Je nutné samostatné vypořádání.")
    last=job.batches.filter(void_record__isnull=True).first()
    if last is None or last.pk!=batch.pk:
        raise ValidationError("Stornovat lze pouze poslední platnou dávku úkolu.")
    movements=[line.movement for line in batch.inputs.all()]
    if not movements:
        raise ValidationError("Dávka nemá skladové výdeje.")
    groups={}
    for m in movements:
        storage=get_storage(plant,m.storage_id)
        if m.kind!="issue" or storage.latest_sequence!=m.sequence or Movement.objects.filter(reverses=m).exists():
            raise ValidationError("Na evidenčním místě existuje novější pohyb. Nelze bezpečně stornovat.")
        event=getattr(m,"valuation",None)
        if event is None or event.plant_id!=plant.pk or event.product_id!=storage.product_id:
            raise ValidationError("Výdej nemá navazující ocenění. Je nutné samostatné vypořádání.")
        groups.setdefault(storage.product_id,[]).append(event)
    for pid,events in groups.items():
        tail=ValuationEvent.objects.filter(plant=plant,product_id=pid,sequence__gte=min(e.sequence for e in events))
        if set(tail.values_list("pk",flat=True))!={e.pk for e in events} or pool(plant,pid)!=max(events,key=lambda e:e.sequence).quantity:
            raise ValidationError("Materiál má novější ocenění nebo pohyb. Nelze bezpečně stornovat.")
    correction=BatchVoid.objects.create(batch=batch,expected_version=version,reason=reason,author=actor)
    for m in sorted(movements,key=lambda m:m.valuation.sequence,reverse=True):
        post_movement(actor,org,plant.pk,m.storage_id,{"kind":"reversal","reverses":str(m.pk),
            "sequence":m.sequence,"request_id":str(uuid5(correction.pk,str(m.pk))),"reason":"Storno výrobní dávky"},
            batch_void=correction)
    job.produced_m3-=batch.quantity_m3
    job.version+=1
    job.save(update_fields=["produced_m3","version"])
    _audit(org,actor,"production.batch_voided",correction,after={"batch_id":str(batch.pk),"job_id":str(job.pk),"version":job.version},reason=reason)
    return batch_rows(job).get(pk=batch.pk)
