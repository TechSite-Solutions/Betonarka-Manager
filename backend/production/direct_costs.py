"""Documented direct non-material costs, not a complete cost or profit report."""
import re
from decimal import Decimal,localcontext
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Sum,Count,Q
from core.models import Organization
from core.services import _audit
from catalog.calculation import uuid_value
from crm.services import text_field
from orders.models import Order
from orders.services import get_order
from .jobs import access
from .services import authorize
from .models import DirectCostEvidence,SharedCostEvidence

CATEGORIES=["energy","labor","fuel","external_transport","direct_service"]

def serialize(row):
    return {"id":str(row.pk),"category":row.category,"source":row.source,"document":row.document,
        "line_reference":row.line_reference,"amount":format(row.amount,".2f"),"currency":"CZK",
        "reason":row.reason,"author":row.author.username,"created_at":row.created_at.isoformat(),
        "order_version":row.order_version}

def scoped_order(actor,org,plant_id,order_id):
    plant=access(actor,org,plant_id)
    authorize(actor,org,"production.direct_cost.view")
    order=get_order(actor,org,order_id)
    if order.plant_id!=plant.pk:
        raise Order.DoesNotExist()
    return plant,order

@transaction.atomic
def report(actor,org,plant_id,order_id,page):
    org=Organization.objects.select_for_update().get(pk=org.pk)
    plant,order=scoped_order(actor,org,plant_id,order_id)
    rows=DirectCostEvidence.objects.filter(plant=plant,order=order)
    totals={r["category"]:r for r in rows.values("category").annotate(total=Sum("amount"),count=Count("id"))}
    with localcontext() as ctx:
        ctx.prec=60
        subtotal=sum((r["total"] for r in totals.values()),Decimal("0"))
    records=list(rows.select_related("author")[(page-1)*50:page*50+1])
    return {"order_id":str(order.pk),"order_version":order.version,"order_status":order.status,
        "currency":"CZK","basis":"documented_direct_nonmaterial_only","complete":False,
        "known_subtotal":format(subtotal,".2f") if totals else None,
        "categories":[{"category":kind,"known_amount":format(totals[kind]["total"],".2f") if kind in totals else None,
            "count":totals[kind]["count"] if kind in totals else 0} for kind in CATEGORIES],
        "entries":[serialize(r) for r in records[:50]],"page":page,"has_next":len(records)>50}

@transaction.atomic
def record(actor,org,plant_id,order_id,data):
    org=Organization.objects.select_for_update().get(pk=org.pk)
    plant,order=scoped_order(actor,org,plant_id,order_id)
    authorize(actor,org,"production.direct_cost.record")
    if data.get("confirm_direct_nonoverlap") is not True:
        raise ValidationError("Potvrďte doložený přímý náklad, který není zahrnut v jiném nákladu.")
    category=data.get("category")
    if category not in CATEGORIES:
        raise ValidationError("Neplatná kategorie přímého nákladu.")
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
    version=data.get("order_version")
    raw=data.get("amount")
    if type(version) is not int or version<1:
        raise ValidationError("Neplatná verze objednávky.")
    if not isinstance(raw,str) or not re.fullmatch(r"[0-9]{1,22}(?:\.[0-9]{1,2})?",raw) or Decimal(raw)<=0:
        raise ValidationError("Zadejte kladnou doloženou částku v Kč bez DPH.")
    amount=Decimal(raw)
    existing=DirectCostEvidence.objects.filter(plant=plant,request_id=request_id).select_related("author").first()
    if existing is not None:
        if (existing.order_id==order.pk and existing.author_id==actor.pk and existing.category==category
            and existing.source==source and existing.document==document and existing.line_reference==line
            and existing.amount==amount and existing.reason==reason and existing.order_version==version):
            return existing,False
        raise ValidationError("Identifikátor požadavku byl již použit.")
    if order.version!=version or order.status!="planned":
        raise ValidationError("Objednávka se změnila nebo není naplánována.")
    if DirectCostEvidence.objects.filter(plant=plant,source=source,document=document,line_reference=line).exists():
        raise ValidationError("Položka podkladu je již evidována.")
    if SharedCostEvidence.objects.filter(plant=plant).filter(Q(source=source,document=document,line_reference=line)|Q(request_id=request_id)).exists():
        raise ValidationError("Podklad nebo identifikátor požadavku je již evidován jako společný náklad.")
    row=DirectCostEvidence.objects.create(plant=plant,order=order,category=category,source=source,document=document,
        line_reference=line,amount=amount,order_version=version,reason=reason,request_id=request_id,author=actor)
    _audit(org,actor,"production.direct_cost_recorded",row,after={"order_id":str(order.pk),"category":category},reason=reason)
    return row,True
