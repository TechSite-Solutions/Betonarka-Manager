"""Immutable plant-level expense evidence, not an approved allocation."""
import re
from datetime import date
from decimal import Decimal
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Q
from core.models import Organization
from core.services import _audit
from catalog.calculation import uuid_value
from crm.services import text_field
from .jobs import access
from .services import authorize
from .models import SharedCostEvidence,DirectCostEvidence

CATEGORIES=["energy","labor","fuel","external_transport","direct_service","depreciation","overhead"]

def period(start,end):
    try:
        if not all(isinstance(s,str) and re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}",s) for s in (start,end)):
            raise ValueError()
        a,b=date.fromisoformat(start),date.fromisoformat(end)
        if not 1900<=a.year<=2199 or b.year>2200 or not 1<=(b-a).days<=366:
            raise ValueError()
    except (ValueError,TypeError,OverflowError) as exc:
        raise ValidationError("Zadejte platné období 1 až 366 dní; konec je výlučný.") from exc
    return a,b

def serialize(row):
    return {"id":str(row.pk),"category":row.category,"period_start":row.period_start.isoformat(),
        "period_end":row.period_end.isoformat(),"source":row.source,"document":row.document,
        "line_reference":row.line_reference,"amount":format(row.amount,".2f"),"currency":"CZK",
        "reason":row.reason,"author":row.author.username,"created_at":row.created_at.isoformat(),
        "status":"pending","allocated":False}

@transaction.atomic
def report(actor,org,plant_id,page,start=None,end=None):
    org=Organization.objects.select_for_update().get(pk=org.pk)
    plant=access(actor,org,plant_id)
    authorize(actor,org,"production.shared_cost.view")
    rows=SharedCostEvidence.objects.filter(plant=plant)
    if start is not None or end is not None:
        a,b=period(start,end)
        rows=rows.filter(period_start__lt=b,period_end__gt=a)
    records=list(rows.select_related("author")[(page-1)*50:page*50+1])
    return {"entries":[serialize(r) for r in records[:50]],"page":page,"has_next":len(records)>50,
        "from":start,"until_exclusive":end,"basis":"pending_unallocated_evidence","complete":False}

@transaction.atomic
def record(actor,org,plant_id,data):
    org=Organization.objects.select_for_update().get(pk=org.pk)
    plant=access(actor,org,plant_id)
    authorize(actor,org,"production.shared_cost.view")
    authorize(actor,org,"production.shared_cost.record")
    if data.get("confirm_evidence_only") is not True:
        raise ValidationError("Potvrďte pouze evidenci nerozděleného nákladu.")
    category=data.get("category")
    if category not in CATEGORIES:
        raise ValidationError("Neplatná kategorie společného nákladu.")
    start,end=period(data.get("period_start"),data.get("period_end"))
    def reference(key,limit):
        value=text_field(data,key,limit,True).upper()
        if len(value)>limit:
            raise ValidationError("Označení podkladu je příliš dlouhé.")
        return value
    source=reference("source",80)
    document=reference("document",100)
    line=reference("line_reference",40)
    reason=text_field(data,"reason",500,True)
    request_id=uuid_value(data.get("request_id"))
    raw=data.get("amount")
    if not isinstance(raw,str) or not re.fullmatch(r"[0-9]{1,22}(?:\.[0-9]{1,2})?",raw) or Decimal(raw)<=0:
        raise ValidationError("Zadejte kladnou doloženou částku v Kč bez DPH.")
    amount=Decimal(raw)
    existing=SharedCostEvidence.objects.filter(plant=plant,request_id=request_id).select_related("author").first()
    if existing is not None:
        if (existing.author_id==actor.pk and existing.category==category and existing.period_start==start
            and existing.period_end==end and existing.source==source and existing.document==document
            and existing.line_reference==line and existing.amount==amount and existing.reason==reason):
            return existing,False
        raise ValidationError("Identifikátor požadavku byl již použit.")
    identity=Q(source=source,document=document,line_reference=line)|Q(request_id=request_id)
    if SharedCostEvidence.objects.filter(plant=plant).filter(identity).exists() or DirectCostEvidence.objects.filter(plant=plant).filter(identity).exists():
        raise ValidationError("Podklad nebo identifikátor požadavku již existuje v evidenci nákladů.")
    row=SharedCostEvidence.objects.create(plant=plant,category=category,period_start=start,period_end=end,
        source=source,document=document,line_reference=line,amount=amount,request_id=request_id,reason=reason,author=actor)
    _audit(org,actor,"production.shared_cost_recorded",row,after={"plant_id":str(plant.pk),"category":category,"status":"pending"},reason=reason)
    return row,True
