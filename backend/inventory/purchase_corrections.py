"""Immutable pending correction evidence; no movement or accounting posting."""
import re
from decimal import Decimal
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Q
from core.models import Organization
from core.services import require_plant_access,_audit
from catalog.calculation import uuid_value
from crm.services import text_field
from .models import PurchaseReceipt,PurchaseCorrectionEvidence
from .purchases import receipt_rows
from .services import authorize,number,check_unit,fmt

def serialize(e):
    if e is None:
        return None
    return {"id":str(e.pk),"receipt_id":str(e.receipt_id),"kind":e.kind,"document":e.document,
        "line_reference":e.line_reference,"quantity":fmt(e.quantity),"unit":e.unit,
        "net_delta":None if e.net_delta is None else format(e.net_delta,".2f"),"currency":"CZK",
        "reason":e.reason,"author":e.author.username,"created_at":e.created_at.isoformat(),"status":"pending"}

@transaction.atomic
def evidence(actor,org,plant_id,receipt_id,data=None):
    org=Organization.objects.select_for_update().get(pk=org.pk)
    authorize(actor,org,"inventory.purchase.view")
    if data is not None:
        authorize(actor,org,"inventory.purchase.correct")
    plant=require_plant_access(actor,org,plant_id)
    receipt=receipt_rows(plant).filter(pk=receipt_id).first()
    if receipt is None:
        raise PurchaseReceipt.DoesNotExist()
    existing=PurchaseCorrectionEvidence.objects.filter(receipt=receipt).select_related("author").first()
    if data is None:
        return existing,False
    if data.get("confirm_evidence_only") is not True:
        raise ValidationError("Potvrďte evidenci bez skladové nebo účetní opravy.")
    kind=data.get("kind")
    if kind not in ("physical_return","price_only","erroneous_receipt"):
        raise ValidationError("Neplatný druh podkladu opravy.")
    document=text_field(data,"document",100,True).upper()
    line=text_field(data,"line_reference",40,True).upper()
    if len(document)>100 or len(line)>40:
        raise ValidationError("Označení dokladu nebo položky je příliš dlouhé.")
    reason=text_field(data,"reason",500,True)
    request_id=uuid_value(data.get("request_id"))
    quantity=None
    delta=None
    product=receipt.movement.storage.product
    if kind=="physical_return":
        quantity=number(data.get("quantity"))
        check_unit(product,quantity)
        if quantity>receipt.movement.delta or data.get("net_delta") is not None:
            raise ValidationError("Množství překračuje původní příjem nebo obsahuje cenovou opravu.")
    elif kind=="price_only":
        raw=data.get("net_delta")
        if data.get("quantity") is not None or not isinstance(raw,str) or not re.fullmatch(r"-?[0-9]{1,22}(?:\.[0-9]{1,2})?",raw) or Decimal(raw)==0:
            raise ValidationError("Zadejte doloženou nenulovou změnu částky bez DPH.")
        delta=Decimal(raw)
    elif data.get("quantity") is not None or data.get("net_delta") is not None:
        raise ValidationError("Chybný příjem se eviduje bez množství nebo cenové změny.")
    if existing is not None:
        if (existing.author_id==actor.pk and existing.request_id==request_id and existing.kind==kind
            and existing.document==document and existing.line_reference==line and existing.reason==reason
            and existing.quantity==quantity and existing.net_delta==delta):
            return existing,False
        raise ValidationError("Příjem již má podklad opravy. Další změna vyžaduje samostatné vypořádání.")
    if PurchaseReceipt.objects.filter(supplier=receipt.supplier,document=document,line_reference=line).exists():
        raise ValidationError("Položka dokladu již existuje jako nákupní příjem.")
    if PurchaseCorrectionEvidence.objects.filter(receipt__supplier=receipt.supplier).filter(
        Q(document=document,line_reference=line)|Q(request_id=request_id)).exists():
        raise ValidationError("Doklad nebo identifikátor požadavku byl již použit.")
    result=PurchaseCorrectionEvidence.objects.create(receipt=receipt,kind=kind,document=document,line_reference=line,
        quantity=quantity,net_delta=delta,unit=product.unit,reason=reason,request_id=request_id,author=actor)
    _audit(org,actor,"inventory.purchase_correction_evidence_recorded",result,
        after={"receipt_id":str(receipt.pk),"kind":kind,"status":"pending"},reason=reason)
    return result,True
