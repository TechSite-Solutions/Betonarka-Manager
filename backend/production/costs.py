"""Planning cost at latest recorded purchase prices, not inventory valuation."""
import re
from decimal import Decimal, ROUND_HALF_UP, localcontext
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from core.models import Organization
from core.services import require_plant_access
from inventory.services import authorize as stock_access, number
from inventory.purchases import receipt_rows
from catalog.calculation import uuid_value
from .services import authorize, products
from .models import RecipeRevision

CATEGORIES=("electricity","labor","fuel","maintenance","transport","waste","overhead","other")
ZERO=Decimal("0")
def money(value):
    if not isinstance(value,str) or not re.fullmatch(r"[0-9]{1,9}(?:\.[0-9]{1,4})?",value):
        raise ValidationError("Zadejte nezápornou částku v Kč.")
    return Decimal(value)

def fmt(value,places=2):
    if value is None:
        return None
    return format(value.quantize(Decimal(1).scaleb(-places),rounding=ROUND_HALF_UP),f".{places}f")

@transaction.atomic
def estimate(actor,org,plant_id,product_id,data):
    org=Organization.objects.select_for_update().get(pk=org.pk)
    authorize(actor,org,"production.cost.view")
    stock_access(actor,org,"inventory.purchase.view")
    plant=require_plant_access(actor,org,plant_id)
    product=products(org,"output").filter(pk=product_id).first()
    if product is None:
        raise ValidationError("Vyberte aktivní beton v m³.")
    recipe=RecipeRevision.objects.filter(plant=plant,product=product).first()
    if recipe is None or not recipe.active:
        raise ValidationError("Chybí platná plánovací receptura.")
    if uuid_value(data.get("recipe_id"))!=recipe.pk:
        raise ValidationError("Receptura byla změněna. Obnovte údaje.")
    volume=number(data.get("volume_m3"))
    if volume>Decimal("1000000"):
        raise ValidationError("Objem je mimo rozsah kalkulace.")
    extras=data.get("per_m3")
    if not isinstance(extras,dict) or set(extras)!=set(CATEGORIES):
        raise ValidationError("Vyplňte všechny druhy dodatečných nákladů, případně zadejte nulu.")
    extra_rates={k:money(extras[k]) for k in CATEGORIES}
    fixed=money(data.get("fixed_cost"))
    sale=data.get("sale_per_m3")
    sale=money(sale) if sale is not None else None
    ids=[uuid_value(i["product_id"]) for i in recipe.ingredients]
    latest={r.movement.storage.product_id:r for r in receipt_rows(plant).filter(
        movement__storage__product_id__in=ids).order_by("movement__storage__product_id","-created_at","-id").distinct("movement__storage__product_id")}
    lines=[]
    missing=[]
    with localcontext() as ctx:
        ctx.prec=50
        known=ZERO
        for ingredient,pid in zip(recipe.ingredients,ids):
            r=latest.get(pid)
            qty=Decimal(ingredient["per_m3"])*volume
            usable=r is not None and r.movement.storage.product.unit==ingredient["unit"]
            price=r.unit_price if usable else None
            cost=qty*price if usable else None
            if cost is None:
                missing.append(ingredient["name"])
            else:
                known+=cost
            lines.append({"product_id":str(pid),"name":ingredient["name"],"unit":ingredient["unit"],
                "per_m3":ingredient["per_m3"],"quantity":fmt(qty,6),"unit_price":fmt(price,4),
                "cost":fmt(cost),"receipt_id":str(r.pk) if usable else None,
                "price_recorded_at":r.created_at.isoformat() if usable else None})
        extras_total=sum(extra_rates.values(),ZERO)*volume+fixed
        complete=not missing
        total=known+extras_total if complete else None
        revenue=volume*sale if sale is not None else None
        difference=revenue-total if revenue is not None and total is not None else None
        margin=difference/revenue*100 if difference is not None and revenue>0 else None
        return {"product_id":str(product.pk),"product_name":product.name,"recipe_id":str(recipe.pk),
            "recipe_version":recipe.version,"volume_m3":fmt(volume,3),"currency":"CZK","basis":"latest_recorded_purchase_net",
            "calculated_at":timezone.now().isoformat(),"materials":lines,"missing_prices":missing,
            "known_material_cost":fmt(known),"material_cost":fmt(known) if complete else None,
            "additional_per_m3":{k:fmt(v,4) for k,v in extra_rates.items()},"fixed_cost":fmt(fixed),
            "additional_cost":fmt(extras_total),"estimated_cost":fmt(total),
            "estimated_cost_per_m3":fmt(total/volume) if total is not None else None,
            "scenario_revenue":fmt(revenue),"scenario_difference":fmt(difference),"scenario_margin_percent":fmt(margin),
            "complete":complete}
