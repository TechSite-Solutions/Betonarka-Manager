"""Counts of other users' audited changes in visible parts of the workspace."""
import re

from django.db.models import Case, CharField, Count, Max, Q, Value, When
from django.db.models.fields.json import KeyTextTransform
from django.db.models.functions import Cast
from django.http import JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET

from inventory.models import Movement
from orders.models import Order
from production.models import ProductionBatch, ProductionJob
from .admin_views import scoped
from .models import AuditEvent
from .services import PERMISSIONS, PLANT_PERMISSIONS, membership_for, visible_plants


def as_text(queryset, field="pk"):
    return queryset.order_by().annotate(scope_key=Cast(field, CharField())).values("scope_key")


def section_filters(actor, org):
    membership = membership_for(actor, org)
    if membership is None:
        return {}
    if membership.role == membership.Role.OWNER:
        permissions = PERMISSIONS if actor.pk == org.owner_id else set()
    else:
        permissions = {grant.permission for grant in membership.grants.all()}
        permissions &= PERMISSIONS if membership.all_plants else PLANT_PERMISSIONS
    modules = set(org.modulestate_set.filter(enabled=True).values_list("key", flat=True))
    plants = visible_plants(actor, org)
    plant_keys = list(map(str, plants.values_list("pk", flat=True)))

    def enables(module, permission):
        return module in modules and permission in permissions

    filters = {}
    orders = as_text(Order.objects.filter(organization=org, plant__in=plants))
    if enables("orders", "orders.view"):
        plan = Q(object_type="order", object_id__in=orders)
        if "dispatch" in modules and "orders.planner_notes.view" in permissions:
            plan |= Q(action__startswith="planner_", after__plant_id__in=plant_keys)
        filters["plan" if "dispatch" in modules else "objednavky"] = plan
    if enables("transport", "transport.view"):
        filters["doprava"] = Q(action__startswith="transport.", order_key__in=orders) | Q(
            action__startswith="transport.resource_", after__plant_id__in=plant_keys,
        )
    if enables("production", "production.view"):
        jobs = ProductionJob.objects.filter(order__organization=org, order__plant__in=plants)
        batches = ProductionBatch.objects.filter(job__in=jobs)
        filters["vyroba"] = (
            Q(action__startswith="production.recipe_", after__plant_id__in=plant_keys)
            | Q(object_type="productionjob", object_id__in=as_text(jobs))
            | Q(object_type="productionbatch", object_id__in=as_text(batches))
            | Q(action__in=["production.job_partially_closed", "production.batch_voided",
                            "production.batch_waste_observed"], job_key__in=as_text(jobs))
            | Q(action="production.raw_waste_observed", after__plant_id__in=plant_keys)
        )
        if "production.direct_cost.view" in permissions:
            filters["vyroba"] |= Q(action="production.direct_cost_recorded", order_key__in=orders)
        if "production.shared_cost.view" in permissions:
            filters["vyroba"] |= Q(action="production.shared_cost_recorded", after__plant_id__in=plant_keys)
    if enables("inventory", "inventory.view"):
        filters["sklad"] = Q(action="inventory.storage_created", after__plant_id__in=plant_keys) | Q(
            object_type="movement", object_id__in=as_text(Movement.objects.filter(storage__plant__in=plants)),
        )
        if "inventory.purchase.view" in permissions:
            filters["sklad"] |= Q(action__startswith="inventory.supplier_", after__plant_id__in=plant_keys)
    if enables("crm", "crm.view"):
        crm = Q(action__in=["customer.created", "customer.changed", "customer.site_added", "customer.contact_added"])
        if "crm.notes" in permissions:
            crm |= Q(action="customer.internal_note_added")
        if "crm.terms.view" in permissions:
            crm |= Q(action__in=["customer.terms_revised", "customer.payment_status_imported"])
        filters["zakaznici"] = crm
    if enables("catalog", "catalog.view"):
        catalog = Q(action__startswith="product.")
        if enables("pricing", "pricing.view"):
            catalog |= Q(action="price.revised", after__customer_id__isnull=False, after__customer_id=None)
        filters["produkty"] = catalog
    administration = Q()
    if {"members.manage", "audit.view"} & permissions:
        administration |= Q(object_type__in=["membership", "invitation"])
    if {"plants.manage", "audit.view"} & permissions:
        administration |= Q(object_type="plant", action="plant.created")
    if {"modules.manage", "audit.view"} & permissions:
        administration |= Q(object_type="modulestate")
    if administration:
        filters["sprava"] = administration
    return filters


@never_cache
@require_GET
def activity(request, organization_id):
    org, error = scoped(request, organization_id)
    if error is not None:
        return error
    after = request.GET.get("after")
    if after is not None and not re.fullmatch(r"[0-9]{1,15}", after):
        return JsonResponse({"error": "Neplatný ukazatel změn."}, status=400)

    filters = section_filters(request.user, org)
    if not filters:
        return JsonResponse({"cursor": 0, "counts": {}})
    combined = Q()
    for condition in filters.values():
        combined |= condition
    visible = AuditEvent.objects.alias(
        order_key=KeyTextTransform("order_id", "after"),
        job_key=KeyTextTransform("job_id", "after"),
    ).filter(combined, organization=org).exclude(actor=request.user)
    cursor = visible.aggregate(latest=Max("pk"))["latest"] or 0
    counts = {}
    if after is not None and int(after) < cursor:
        records = visible.filter(pk__gt=int(after), pk__lte=cursor).order_by().annotate(
            section=Case(*(When(condition, then=Value(section)) for section, condition in filters.items()),
                         output_field=CharField()),
        ).values("section").annotate(count=Count("pk"))
        counts = {row["section"]: row["count"] for row in records}
    return JsonResponse({"cursor": cursor, "counts": counts})
