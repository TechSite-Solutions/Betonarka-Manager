"""Plant-scoped stock ledger. All writes serialize with the organization lock."""
import re
from decimal import Decimal
from django.core.exceptions import PermissionDenied,ValidationError
from django.db import transaction
from django.db.models import OuterRef,Subquery
from core.models import Organization,ModuleState
from core.services import require,require_plant_access,_audit
from catalog.models import Product
from catalog.calculation import uuid_value
from crm.services import text_field
from .models import Storage,Movement,KINDS

ZERO=Decimal("0")
MAX=Decimal("999999999999.999")

def authorize(actor,org,permission="inventory.view"):
    require(actor,org,"inventory.view")
    require(actor,org,permission)
    if not ModuleState.objects.filter(organization=org,key="inventory",enabled=True).exists():
        raise PermissionDenied("Modul Sklad není zapnutý.")

def number(value,allow_zero=False):
    if not isinstance(value,str) or not re.fullmatch(r"[0-9]{1,12}(?:\.[0-9]{1,3})?",value):
        raise ValidationError("Neplatné množství.")
    n=Decimal(value)
    if not allow_zero and n<=ZERO:
        raise ValidationError("Množství musí být kladné.")
    return n

def check_unit(product,n):
    if product.unit=="ks" and n!=n.to_integral_value():
        raise ValidationError("Počet kusů musí být celé číslo.")

def rows(plant):
    latest=Movement.objects.filter(storage_id=OuterRef("pk")).order_by("-sequence")
    return Storage.objects.filter(plant=plant).select_related("product").annotate(
        latest_balance=Subquery(latest.values("balance")[:1]),
        latest_sequence=Subquery(latest.values("sequence")[:1]))

def get_storage(plant,storage_id):
    s=rows(plant).filter(pk=storage_id).first()
    if s is None:
        raise Storage.DoesNotExist()
    return s

def fmt(n):
    return None if n is None else format(n,".3f")

def summary(s):
    balance=s.latest_balance
    free=None if balance is None or s.capacity is None else max(ZERO,s.capacity-balance)
    over=None if balance is None or s.capacity is None else max(ZERO,balance-s.capacity)
    return {"id":str(s.pk),"code":s.code,"name":s.name,"kind":s.kind,
        "product_id":str(s.product_id),"product_name":s.product.name,"sku":s.product.sku,
        "unit":s.product.unit,"product_active":s.product.active,"capacity":fmt(s.capacity),
        "balance":fmt(balance),"sequence":s.latest_sequence or 0,"free":fmt(free),"over":fmt(over)}

def movement_json(m):
    return {"id":str(m.pk),"sequence":m.sequence,"kind":m.kind,"delta":fmt(m.delta),
        "balance":fmt(m.balance),"reverses":str(m.reverses_id) if m.reverses_id else None,
        "reason":m.reason,"author":m.author.username,"created_at":m.created_at.isoformat()}

@transaction.atomic
def create_storage(actor,org,plant_id,data):
    org=Organization.objects.select_for_update().get(pk=org.pk)
    authorize(actor,org,"inventory.manage")
    plant=require_plant_access(actor,org,plant_id)
    product=Product.objects.filter(organization=org,active=True,category__in=["material","precast"],
        unit__in=["kg","t","m3","ks","prms"],pk=uuid_value(data.get("product_id"))).first()
    if product is None:
        raise ValidationError("Vyberte aktivní skladovatelný produkt.")
    code=text_field(data,"code",40,True).upper()
    if not re.fullmatch(r"[A-Z0-9][A-Z0-9._-]{0,39}",code):
        raise ValidationError("Neplatný kód skladu.")
    kind=data.get("kind")
    if not isinstance(kind,str) or kind not in dict(KINDS):
        raise ValidationError("Neplatný druh skladu.")
    cap=None if data.get("capacity") is None else number(data.get("capacity"))
    if cap is not None:
        check_unit(product,cap)
    s=Storage(plant=plant,product=product,code=code,name=text_field(data,"name",200,True),kind=kind,capacity=cap)
    s.full_clean()
    s.save()
    _audit(org,actor,"inventory.storage_created",s,after={"plant_id":str(plant.pk),"product_id":str(product.pk),"code":code})
    return get_storage(plant,s.pk)

@transaction.atomic
def post_movement(actor,org,plant_id,storage_id,data,*,purchase_net=None,batch_void=None):
    org=Organization.objects.select_for_update().get(pk=org.pk)
    authorize(actor,org,"inventory.move")
    plant=require_plant_access(actor,org,plant_id)
    storage=get_storage(plant,storage_id)
    kind=data.get("kind")
    if kind not in ("count","receipt","issue","reversal"):
        raise ValidationError("Neplatný druh pohybu.")
    if kind in ("count","reversal"):
        authorize(actor,org,"inventory.adjust")
    request_id=uuid_value(data.get("request_id"))
    reason=text_field(data,"reason",500,True)
    expected=data.get("sequence")
    if type(expected) is not int or expected<0:
        raise ValidationError("Neplatná verze zásoby.")
    target=None
    amount=None
    if kind=="reversal":
        target=Movement.objects.filter(storage=storage,pk=uuid_value(data.get("reverses"))).first()
        if target is None or target.kind not in ("receipt","issue"):
            raise ValidationError("Stornovat lze pouze příjem nebo výdej tohoto skladu.")
    else:
        amount=number(data.get("quantity"),kind=="count")
        check_unit(storage.product,amount)
    existing=Movement.objects.filter(storage=storage,request_id=request_id).select_related("author").first()
    if existing:
        same=existing.author_id==actor.pk and existing.sequence==expected+1 and existing.kind==kind and existing.reason==reason
        if kind=="reversal":
            same=same and existing.reverses_id==target.pk
        elif kind=="count":
            same=same and existing.balance==amount
        else:
            same=same and abs(existing.delta)==amount
        if not same:
            raise ValidationError("Identifikátor požadavku byl již použit.")
        return existing
    if expected!=(storage.latest_sequence or 0):
        raise ValidationError("Zásoba byla změněna. Obnovte údaje.")
    prior=storage.latest_balance
    if prior is None and kind!="count":
        raise ValidationError("Nejdříve proveďte počáteční inventuru.")
    if kind=="count":
        balance=amount
        delta=balance-(prior if prior is not None else ZERO)
    elif kind=="reversal":
        from .models import PurchaseReceipt
        if PurchaseReceipt.objects.filter(movement=target).exists():
            raise ValidationError("Nákupní příjem nelze stornovat samostatným skladovým pohybem.")
        from production.models import BatchInput
        linked=BatchInput.objects.filter(movement=target).first()
        if linked is not None and (batch_void is None or batch_void.batch_id!=linked.batch_id):
            raise ValidationError("Výdej výrobní dávky nelze stornovat samostatně.")
        if batch_void is not None and (linked is None or target.kind!="issue"):
            raise ValidationError("Neplatná oprava výrobní dávky.")
        if Movement.objects.filter(reverses=target).exists():
            raise ValidationError("Pohyb již byl stornován.")
        if Movement.objects.filter(storage=storage,kind="count",sequence__gt=target.sequence).exists():
            raise ValidationError("Pohyb je starší než poslední inventura. Použijte novou inventuru.")
        delta=-target.delta
        balance=prior+delta
    else:
        delta=amount if kind=="receipt" else -amount
        balance=prior+delta
    if balance<ZERO:
        raise ValidationError("Výdej by vytvořil zápornou zásobu.")
    if balance>MAX:
        raise ValidationError("Zásoba překračuje povolený číselný rozsah.")
    m=Movement(storage=storage,sequence=expected+1,request_id=request_id,kind=kind,delta=delta,
        balance=balance,reverses=target,reason=reason,author=actor)
    m.full_clean()
    m.save()
    from .valuation import record_movement
    record_movement(m,plant,prior,purchase_net,batch_void=batch_void)
    _audit(org,actor,"inventory.movement_recorded",m,after={"storage_id":str(storage.pk),"sequence":m.sequence,"kind":kind})
    return m
