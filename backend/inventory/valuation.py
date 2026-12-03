"""Moving weighted-average management value for one plant/material pool.

Called under the same organization lock as every stock mutation. Historical
movements predating activation are not retrospectively priced.
"""
import re
from decimal import Decimal, ROUND_HALF_UP, localcontext
from django.core.exceptions import ValidationError
from django.db import transaction
from core.models import Organization
from core.services import require_plant_access,_audit
from catalog.models import Product
from crm.services import text_field
from .models import ValuationEvent
from .services import authorize,rows,number

ZERO=Decimal("0")
CENT=Decimal(".01")

def money(n):
    return n.quantize(CENT,rounding=ROUND_HALF_UP)

def latest(plant,product_id):
    return ValuationEvent.objects.filter(plant=plant,product_id=product_id).first()

def pool(plant,product_id):
    quantities=list(rows(plant).filter(product_id=product_id).values_list("latest_balance",flat=True))
    return sum(quantities,ZERO) if quantities and all(q is not None for q in quantities) else None

def serialize(event,quantity):
    # A newly registered uninitialized location must invalidate the displayed value.
    value=ZERO if quantity==ZERO else (event.value if event and event.quantity==quantity and quantity is not None else None)
    with localcontext() as ctx:
        ctx.prec=60
        average=value/quantity if value is not None and quantity is not None and quantity>ZERO else None
        return {"quantity":format(quantity,".3f") if quantity is not None else None,
            "value":format(value,".2f") if value is not None else None,
            "average":format(average.quantize(Decimal(".0001"),rounding=ROUND_HALF_UP),".4f") if average is not None else None,
            "sequence":event.sequence if event else 0,
            "method":event.method if event else "uninitialized",
            "valued_at":event.created_at.isoformat() if event else None,
            "complete":value is not None}

def record_movement(m,plant,prior_location_balance,purchase_net=None,*,batch_void=None):
    """Internal service only. purchase_net must come from the priced receipt service."""
    pid=m.storage.product_id
    previous=latest(plant,pid)
    with localcontext() as ctx:
        ctx.prec=60
        after=pool(plant,pid)
        before=after-m.delta if after is not None and prior_location_balance is not None else None
        known_before=ZERO if before==ZERO else (
            previous.value if previous and before is not None and previous.quantity==before else None)
        value=None
        issue_cost=None
        method="unknown"
        if after is not None:
            if m.kind=="issue" and known_before is not None and before and before>ZERO:
                issue_cost=money(known_before*(-m.delta)/before)
                value=known_before-issue_cost
                method="weighted_issue"
            elif m.kind=="receipt" and purchase_net is not None and known_before is not None:
                value=known_before+purchase_net
                method="priced_receipt"
            elif m.kind=="count" and known_before is not None and before is not None and m.delta<=ZERO:
                value=money(known_before*after/before) if before>ZERO else ZERO
                method="count_decrease" if m.delta<ZERO else "count_unchanged"
            elif m.kind=="reversal" and batch_void is not None:
                original=getattr(m.reverses,"valuation",None)
                if original is not None and original.issue_cost is not None and known_before is not None:
                    value=known_before+original.issue_cost
                    method="batch_void_restore"
            # Unpriced positive entries and independent reversals invalidate the value.
            if after==ZERO:
                value=ZERO
                if method=="unknown":
                    method="empty"
        return ValuationEvent.objects.create(plant=plant,product_id=pid,movement=m,
            sequence=(previous.sequence if previous else 0)+1,quantity=after,value=value,
            issue_cost=issue_cost,method=method,reason="",author=m.author)

@transaction.atomic
def checkpoint(actor,org,plant_id,product_id,data):
    org=Organization.objects.select_for_update().get(pk=org.pk)
    authorize(actor,org,"inventory.valuation.view")
    authorize(actor,org,"inventory.valuation.manage")
    plant=require_plant_access(actor,org,plant_id)
    product=Product.objects.filter(organization=org,pk=product_id,storages__plant=plant).distinct().first()
    if product is None:
        raise ValidationError("Materiál není ve skladu betonárny.")
    current=pool(plant,product.pk)
    previous=latest(plant,product.pk)
    sequence=data.get("sequence")
    if type(sequence) is not int or sequence!=(previous.sequence if previous else 0):
        raise ValidationError("Ocenění nebo zásoba se změnily. Obnovte údaje.")
    if current is None or current<=ZERO:
        raise ValidationError("Nejprve ověřte kladnou zásobu všech míst.")
    quantity=data.get("quantity")
    if not isinstance(quantity,str) or not re.fullmatch(r"[0-9]{1,21}(?:\.[0-9]{1,3})?",quantity) or Decimal(quantity)!=current:
        raise ValidationError("Množství zásoby se změnilo. Obnovte údaje.")
    if serialize(previous,current)["complete"]:
        raise ValidationError("Zásoba již má platné ocenění. Přecenění není povoleno.")
    raw=data.get("value")
    if not isinstance(raw,str) or not re.fullmatch(r"[0-9]{1,22}(?:\.[0-9]{1,2})?",raw):
        raise ValidationError("Zadejte doloženou celkovou hodnotu zásoby v Kč bez DPH.")
    reason=text_field(data,"reason",500,True)
    event=ValuationEvent.objects.create(plant=plant,product=product,sequence=sequence+1,
        quantity=current,value=Decimal(raw),method="verified_checkpoint",reason=reason,author=actor)
    _audit(org,actor,"inventory.valuation_initialized",event,
        after={"plant_id":str(plant.pk),"product_id":str(product.pk),"sequence":event.sequence})
    return serialize(event,current)
