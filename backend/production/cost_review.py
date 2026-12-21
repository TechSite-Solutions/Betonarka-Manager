"""Coherent read-only coverage review; no unreconciled combined cost or margin."""
from django.db import transaction
from django.core.exceptions import ValidationError
from core.models import Organization
from inventory.services import authorize as stock_access
from .services import authorize
from .jobs import access
from .actual_costs import order_report
from .direct_costs import report
from .models import BatchInput

@transaction.atomic
def review(actor,org,plant_id,order_id):
    # Both component reports and the issue count observe the same organization lock.
    # Require both grants before calculating either component; no new grant bypass.
    org=Organization.objects.select_for_update().get(pk=org.pk)
    plant=access(actor,org,plant_id)
    authorize(actor,org,"production.actual_cost.view")
    stock_access(actor,org,"inventory.valuation.view")
    authorize(actor,org,"production.direct_cost.view")
    material=order_report(actor,org,plant_id,order_id)
    direct=report(actor,org,plant_id,order_id,1)
    issue_count=BatchInput.objects.filter(batch__plant=plant,batch__job__order_id=order_id,
        batch__void_record__isnull=True).count()
    known_count=issue_count-material["unknown_issues"]
    if known_count<0:
        raise ValidationError("Nesoulad v evidenci ocenění výdejů.")
    missing=[c["category"] for c in direct["categories"] if c["count"]==0]
    blockers=["direct_coverage_unverified","nonoverlap_unverified","shared_costs_unallocated","reconciliation_pending"]
    if not material["production_complete"]:
        blockers.append("production_incomplete")
    if not material["valuation_complete"]:
        blockers.append("material_valuation_incomplete")
    if missing:
        blockers.append("direct_categories_missing")
    return {"order_id":material["order_id"],"order_version":direct["order_version"],
        "currency":"CZK","basis":"separate_recorded_components_unreconciled",
        "planned_m3":material["planned_m3"],"produced_m3":material["produced_m3"],
        "production_complete":material["production_complete"],"unclassified_lines":material["unclassified_lines"],
        "material":{"known_amount":material["known_cost"] if known_count else None,
            "recorded_batches_amount":material["actual_cost"],"valuation_complete":material["valuation_complete"],
            "issue_count":issue_count,"known_issues":known_count,"unknown_issues":material["unknown_issues"]},
        "direct":{"known_amount":direct["known_subtotal"],"categories":direct["categories"],
            "missing_categories":missing,"coverage_verified":False},
        "complete":False,"nonoverlap_verified":False,"combined_cost":None,
        "full_cost":None,"cost_per_m3":None,"margin":None,"blockers":blockers}
