"""Purchase receipts: measured stock plus net CZK purchase price, not accounting."""
import hashlib
import json
import re
from decimal import Decimal,ROUND_HALF_UP,localcontext
from uuid import uuid5
from django.core.exceptions import ValidationError
from django.db import transaction
from core.models import Organization
from core.services import require_plant_access,_audit
from catalog.calculation import uuid_value
from crm.services import text_field
from .services import authorize,get_storage,number,post_movement
from .models import Supplier,PurchaseReceipt,Movement,PurchaseCorrectionEvidence

def supplier_json(s):
    return {"id":str(s.pk),"name":s.name,"ico":s.ico,"contact":s.contact,"active":s.active,"version":s.version}

def supplier_fields(data):
    ico=text_field(data,"ico",8)
    if ico and not re.fullmatch(r"[0-9]{8}",ico):
        raise ValidationError("IČO musí mít osm číslic.")
    return {"name":text_field(data,"name",200,True),"ico":ico,"contact":text_field(data,"contact",250)}

@transaction.atomic
def save_supplier(actor,org,plant_id,data,supplier_id=None):
    org=Organization.objects.select_for_update().get(pk=org.pk)
    authorize(actor,org,"inventory.purchase.view")
    authorize(actor,org,"inventory.purchase.manage")
    plant=require_plant_access(actor,org,plant_id)
    values=supplier_fields(data)
    if supplier_id is None:
        s=Supplier(plant=plant,**values)
        action="inventory.supplier_created"
        reason=""
    else:
        s=Supplier.objects.filter(plant=plant,pk=supplier_id).first()
        if s is None:
            raise Supplier.DoesNotExist()
        if type(data.get("version")) is not int or data["version"]!=s.version or type(data.get("active")) is not bool:
            raise ValidationError("Dodavatel byl změněn nebo stav není platný.")
        reason=text_field(data,"reason",500,True)
        for k,v in values.items():
            setattr(s,k,v)
        s.active=data["active"]
        s.version+=1
        action="inventory.supplier_changed"
    s.full_clean()
    s.save()
    _audit(org,actor,action,s,after={"plant_id":str(plant.pk),"version":s.version,"active":s.active},reason=reason)
    return s

def net_line_total(quantity,unit_price):
    # A 15-digit quantity and a 15-digit unit price can exceed Decimal's
    # default working precision. Round exactly once, at the currency scale.
    with localcontext() as ctx:
        ctx.prec=50
        total=(quantity*unit_price).quantize(Decimal(".01"),rounding=ROUND_HALF_UP)
    if total>=Decimal("10000000000000000000000"):
        raise ValidationError("Cena překračuje povolený rozsah.")
    return total

def receipt_rows(plant):
    return PurchaseReceipt.objects.filter(supplier__plant=plant,movement__storage__plant=plant).select_related("movement__storage__product","supplier","author")

def receipt_json(r):
    m=r.movement
    p=m.storage.product
    return {"id":str(r.pk),"supplier":r.supplier_snapshot,"supplier_id":str(r.supplier_id),
        "document":r.document,"line_reference":r.line_reference,"product_id":str(p.pk),
        "product_name":p.name,"sku":p.sku,"unit":p.unit,"storage_code":m.storage.code,
        "quantity":format(m.delta,".3f"),"unit_price":format(r.unit_price,".4f"),
        "net_total":format(r.net_total,".2f"),"movement_id":str(m.pk),"created_at":r.created_at.isoformat(),
        "author":r.author.username,"currency":"CZK","tax_basis":"net"}

@transaction.atomic
def receive(actor,org,plant_id,data):
    org=Organization.objects.select_for_update().get(pk=org.pk)
    authorize(actor,org,"inventory.purchase.view")
    authorize(actor,org,"inventory.purchase.manage")
    authorize(actor,org,"inventory.move")
    plant=require_plant_access(actor,org,plant_id)
    sid=uuid_value(data.get("supplier_id"))
    s=Supplier.objects.filter(plant=plant,pk=sid).first()
    if s is None:
        raise Supplier.DoesNotExist()
    storage=get_storage(plant,uuid_value(data.get("storage_id")))
    document=text_field(data,"document",100,True).upper()
    line=text_field(data,"line_reference",40,True).upper()
    if len(document)>100 or len(line)>40:
        raise ValidationError("Označení dokladu nebo položky je příliš dlouhé.")
    request_id=uuid_value(data.get("request_id"))
    seq=data.get("sequence")
    if type(seq) is not int or seq<0:
        raise ValidationError("Neplatná verze zásoby.")
    qty=number(data.get("quantity"))
    price=data.get("unit_price")
    if not isinstance(price,str) or not re.fullmatch(r"[0-9]{1,11}(?:\.[0-9]{1,4})?",price):
        raise ValidationError("Neplatná nákupní cena bez DPH.")
    price=Decimal(price)
    total=net_line_total(qty,price)
    fingerprint=hashlib.sha256(json.dumps([str(storage.pk),document,line,seq,format(qty,".3f"),format(price,".4f")],ensure_ascii=False).encode()).hexdigest()
    existing=receipt_rows(plant).filter(supplier=s,request_id=request_id).first()
    if existing:
        if existing.author_id!=actor.pk or existing.fingerprint!=fingerprint:
            raise ValidationError("Identifikátor požadavku byl již použit.")
        return existing
    if not s.active or not storage.product.active:
        raise ValidationError("Dodavatel nebo materiál není aktivní.")
    if PurchaseReceipt.objects.filter(supplier=s,document=document,line_reference=line).exists():
        raise ValidationError("Tato položka dokladu již byla přijata.")
    if PurchaseCorrectionEvidence.objects.filter(receipt__supplier=s,document=document,line_reference=line).exists():
        raise ValidationError("Položka dokladu je již evidována jako podklad opravy.")
    movement_id=uuid5(request_id,str(s.pk))
    if Movement.objects.filter(storage=storage,request_id=movement_id).exists():
        raise ValidationError("Identifikátor skladového pohybu je již použit.")
    m=post_movement(actor,org,plant.pk,storage.pk,{"kind":"receipt","quantity":format(qty,".3f"),
        "sequence":seq,"request_id":str(movement_id),"reason":"Nákupní příjem"},purchase_net=total)
    r=PurchaseReceipt.objects.create(supplier=s,movement=m,document=document,line_reference=line,
        unit_price=price,net_total=total,supplier_snapshot={"name":s.name,"ico":s.ico},
        fingerprint=fingerprint,request_id=request_id,author=actor)
    _audit(org,actor,"inventory.purchase_received",r,after={"movement_id":str(m.pk),"plant_id":str(plant.pk)})
    return receipt_rows(plant).get(pk=r.pk)


@transaction.atomic
def receipt_review(actor,org,plant_id,receipt_id,page):
    """Read-only review of the receipt location and the plant-wide valuation pool."""
    from .models import ValuationEvent
    from .services import movement_json,fmt
    from .valuation import latest,pool,serialize
    org=Organization.objects.select_for_update().get(pk=org.pk)
    authorize(actor,org,"inventory.purchase.view")
    authorize(actor,org,"inventory.valuation.view")
    plant=require_plant_access(actor,org,plant_id)
    receipt=receipt_rows(plant).filter(pk=receipt_id).first()
    if receipt is None:
        raise PurchaseReceipt.DoesNotExist()
    original=receipt.movement
    storage=get_storage(plant,original.storage_id)
    subsequent=Movement.objects.filter(storage=storage,sequence__gt=original.sequence)
    anchor=ValuationEvent.objects.filter(plant=plant,product_id=storage.product_id,movement=original).first()
    current=serialize(latest(plant,storage.product_id),pool(plant,storage.product_id))
    # No timestamp-based inference when the historical valuation anchor is absent.
    def event_json(event):
        movement=event.movement
        return {"id":str(event.pk),"sequence":event.sequence,"method":event.method,
            "quantity":fmt(event.quantity),"value":None if event.value is None else format(event.value,".2f"),
            "issue_cost":None if event.issue_cost is None else format(event.issue_cost,".2f"),
            "movement_id":str(event.movement_id) if event.movement_id else None,
            "storage_code":movement.storage.code if movement else None,
            "movement_kind":movement.kind if movement else None,"created_at":event.created_at.isoformat()}
    events=[] if anchor is None else list(ValuationEvent.objects.filter(plant=plant,
        product_id=storage.product_id,sequence__gt=anchor.sequence).select_related("movement__storage").order_by("sequence")[(page-1)*50:page*50+1])
    movements=list(subsequent.select_related("author").order_by("sequence")[(page-1)*50:page*50+1])
    return {"receipt":receipt_json(receipt),"original_movement":movement_json(original),
        "current_location_balance":fmt(storage.latest_balance),"current_location_sequence":storage.latest_sequence,
        "current_pool":current,"valuation_anchor":event_json(anchor) if anchor else None,
        "later_location_movements":[movement_json(m) for m in movements[:50]],
        "later_pool_events":[event_json(e) for e in events[:50]],
        "page":page,"has_next":len(movements)>50 or len(events)>50,
        "pool_history_known":anchor is not None,"basis":"read_only_review_not_return_eligibility"}
