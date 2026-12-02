"""Hypothetical allocation by scheduled concrete volume, never an actual cost posting."""
import re
from datetime import date,timedelta
from decimal import Decimal,localcontext
from django.core.exceptions import ValidationError
from django.db import transaction
from core.models import Organization
from orders.services import rows,schedule
from .jobs import access
from .services import authorize

def money(cents):
    return f"{cents//100}.{cents%100:02d}"

def volume(thousandths):
    return f"{thousandths//1000}.{thousandths%1000:03d}"

def split(cents,weights):
    """Integer largest remainder: conserve every cent, ties by stable order ID."""
    total=sum(weights.values())
    if not total:
        return {},cents
    shares={}
    remainders=[]
    for key,weight in weights.items():
        shares[key],remainder=divmod(cents*weight,total)
        remainders.append((remainder,key))
    left=cents-sum(shares.values())
    for _,key in sorted(remainders,key=lambda item:(-item[0],item[1]))[:left]:
        shares[key]+=1
    return shares,0

@transaction.atomic
def preview(actor,org,plant_id,data):
    org=Organization.objects.select_for_update().get(pk=org.pk)
    plant=access(actor,org,plant_id)
    authorize(actor,org,"production.direct_cost.view")
    if data.get("confirm_preview_only") is not True:
        raise ValidationError("Potvrďte pouze modelový výpočet.")
    raw=data.get("amount")
    if not isinstance(raw,str) or not re.fullmatch(r"[0-9]{1,22}(?:\.[0-9]{1,2})?",raw) or Decimal(raw)<=0:
        raise ValidationError("Zadejte kladnou modelovou částku v Kč bez DPH.")
    start_text=data.get("from")
    days=data.get("days")
    try:
        if not isinstance(start_text,str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}",start_text):
            raise ValueError()
        start=date.fromisoformat(start_text)
        if not 1900<=start.year<=2199 or type(days) is not int or not 1<=days<=31:
            raise ValueError()
        end=start+timedelta(days=days)
    except (ValueError,TypeError,OverflowError) as exc:
        raise ValidationError("Zadejte období 1 až 31 dní.") from exc
    selected=list(rows(actor,org).filter(plant=plant,status="planned",
        scheduled_at__gte=schedule(start.isoformat()+"T00:00",plant),
        scheduled_at__lt=schedule(end.isoformat()+"T00:00",plant)).order_by("id")[:1001])
    if len(selected)>1000:
        raise ValidationError("Příliš mnoho objednávek. Zkraťte období.")
    weights={}
    names={}
    with localcontext() as ctx:
        ctx.prec=60
        cents=int(Decimal(raw)*100)
        for order in selected:
            weight=0
            for line in order.calculation.snapshot["lines"]:
                if line["unit"]!="m3":
                    continue
                if not line.get("category"):
                    raise ValidationError("Starší nezařazená položka v m³. Nelze bezpečně určit základ rozdělení.")
                if line["category"]!="concrete":
                    continue
                qty=Decimal(line["quantity"])*1000
                if qty<=0 or qty!=qty.to_integral_value():
                    raise ValidationError("Neplatný plánovaný objem betonu.")
                weight+=int(qty)
            if weight:
                key=str(order.pk)
                weights[key]=weight
                names[key]=order.calculation.snapshot["customer_name"]
    shares,unallocated=split(cents,weights)
    return {"basis":"hypothetical_scheduled_concrete_volume","currency":"CZK","from":start.isoformat(),
        "until_exclusive":end.isoformat(),"amount":money(cents),"planned_m3":volume(sum(weights.values())),
        "allocated":money(sum(shares.values())),"unallocated":money(unallocated),
        "order_count":len(weights),"excluded_nonconcrete_orders":len(selected)-len(weights),
        "persisted":False,"actual_cost":False,"rows":[{"order_id":key,"customer_name":names[key],
            "planned_m3":volume(weights[key]),"amount":money(shares[key])} for key in sorted(weights)]}
