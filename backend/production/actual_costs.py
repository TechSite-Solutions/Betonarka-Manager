"""Read-only historical material cost report. Never substitute today's prices."""
from decimal import Decimal, ROUND_HALF_UP, localcontext
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Prefetch
from core.models import Organization
from inventory.services import authorize as stock_access
from orders.services import get_order
from orders.models import Order
from .services import authorize
from .jobs import access
from .models import ProductionBatch,BatchInput

ZERO=Decimal("0")
def fmt(n,places=2):
    return None if n is None else format(n.quantize(Decimal(1).scaleb(-places),rounding=ROUND_HALF_UP),f".{places}f")

def batch_report(batch):
    materials={}
    for i in batch.job.recipe.ingredients:
        materials[i["product_id"]]={"name":i["name"],"unit":i["unit"],
            "norm":Decimal(i["per_m3"])*batch.quantity_m3,"quantity":ZERO,"known_cost":ZERO,"missing":0}
    for line in batch.inputs.all():
        m=line.movement
        p=m.storage.product
        v=materials.get(str(p.pk))
        if v is None or v["unit"]!=p.unit:
            raise ValidationError("Výrobní dávka neodpovídá uložené receptuře.")
        v["quantity"]-=m.delta
        cost_event=getattr(m,"valuation",None)
        if cost_event is None or cost_event.issue_cost is None or cost_event.plant_id!=batch.plant_id or cost_event.product_id!=p.pk:
            v["missing"]+=1
        else:
            v["known_cost"]+=cost_event.issue_cost
    result=[]
    known=ZERO
    missing=0
    norm_cost=ZERO
    for pid,v in materials.items():
        qty=v["quantity"]
        if qty<=ZERO:
            raise ValidationError("Výrobní dávka nemá úplné množství vstupů.")
        known+=v["known_cost"]
        missing+=v["missing"]
        complete=v["missing"]==0
        # Same actual allocated unit cost on both quantities; not a historical price forecast.
        benchmark=v["known_cost"]*v["norm"]/qty if complete else None
        if benchmark is not None:
            norm_cost+=benchmark
        result.append({"product_id":pid,"name":v["name"],"unit":v["unit"],
            "norm_quantity":fmt(v["norm"],6),"actual_quantity":fmt(qty,3),
            "quantity_difference":fmt(qty-v["norm"],6),"known_cost":fmt(v["known_cost"]),
            "actual_cost":fmt(v["known_cost"]) if complete else None,
            "norm_at_actual_price":fmt(benchmark),
            "consumption_variance":fmt(v["known_cost"]-benchmark) if benchmark is not None else None,
            "unknown_issues":v["missing"]})
    return {"id":str(batch.pk),"job_id":str(batch.job_id),"product_id":str(batch.job.recipe.product_id),
        "product_name":batch.job.recipe.product.name,"recipe_version":batch.job.recipe.version,
        "reference":batch.reference,"recorded_at":batch.created_at.isoformat(),
        "quantity_m3":fmt(batch.quantity_m3,3),"known_cost":fmt(known),
        "actual_cost":fmt(known) if not missing else None,
        "cost_per_m3":fmt(known/batch.quantity_m3) if not missing else None,
        "norm_at_actual_price":fmt(norm_cost) if not missing else None,
        "consumption_variance":fmt(known-norm_cost) if not missing else None,
        "unknown_issues":missing,"materials":result}

@transaction.atomic
def order_report(actor,org,plant_id,order_id):
    org=Organization.objects.select_for_update().get(pk=org.pk)
    plant=access(actor,org,plant_id)
    authorize(actor,org,"production.actual_cost.view")
    stock_access(actor,org,"inventory.valuation.view")
    order=get_order(actor,org,order_id)
    if order.plant_id!=plant.pk:
        raise Order.DoesNotExist()
    rows=ProductionBatch.objects.filter(plant=plant,job__order=order,void_record__isnull=True)
    if rows.count()>500 or BatchInput.objects.filter(batch__in=rows).count()>10000:
        raise ValidationError("Příliš mnoho dávek nebo vstupů pro souhrn objednávky.")
    batches=list(rows.select_related("job__recipe__product").prefetch_related(Prefetch(
        "inputs",queryset=BatchInput.objects.select_related("movement__storage__product","movement__valuation"))))
    with localcontext() as ctx:
        ctx.prec=60
        planned={}
        unclassified=0
        for line in order.calculation.snapshot["lines"]:
            if line["unit"]=="m3" and not line.get("category"):
                unclassified+=1
            if line["unit"]=="m3" and line.get("category")=="concrete":
                p=planned.setdefault(line["product_id"],{"product_id":line["product_id"],"name":line["name"],
                    "planned":ZERO,"produced":ZERO,"known":ZERO,"unknown":0,"batches":0})
                p["planned"]+=Decimal(line["quantity"])
        reports=[]
        total=ZERO
        known=ZERO
        missing=0
        for b in batches:
            r=batch_report(b)
            if r["product_id"] not in planned:
                raise ValidationError("Výrobní dávka není betonovou položkou objednávky.")
            p=planned[r["product_id"]]
            p["produced"]+=b.quantity_m3
            p["known"]+=Decimal(r["known_cost"])
            p["unknown"]+=r["unknown_issues"]
            p["batches"]+=1
            total+=b.quantity_m3
            known+=Decimal(r["known_cost"])
            missing+=r["unknown_issues"]
            reports.append(r)
        output=[]
        for p in planned.values():
            complete=p["batches"]>0 and p["unknown"]==0
            output.append({"product_id":p["product_id"],"name":p["name"],
                "planned_m3":fmt(p["planned"],3),"produced_m3":fmt(p["produced"],3),
                "known_cost":fmt(p["known"]),"actual_cost":fmt(p["known"]) if complete else None,
                "cost_per_m3":fmt(p["known"]/p["produced"]) if complete else None,
                "unknown_issues":p["unknown"]})
        planned_total=sum((p["planned"] for p in planned.values()),ZERO)
        production_complete=bool(planned) and not unclassified and all(p["produced"]==p["planned"] for p in planned.values())
        valued=bool(batches) and not missing
        return {"order_id":str(order.pk),"customer_name":order.calculation.snapshot["customer_name"],
            "currency":"CZK","basis":"historical_allocated_material_issue_cost",
            "planned_m3":fmt(planned_total,3),"produced_m3":fmt(total,3),
            "production_complete":production_complete,"valuation_complete":valued,
            "unclassified_lines":unclassified,"unknown_issues":missing,"known_cost":fmt(known),
            "actual_cost":fmt(known) if valued else None,
            "cost_per_m3":fmt(known/total) if valued and total>ZERO else None,
            "products":output,"batches":reports}
