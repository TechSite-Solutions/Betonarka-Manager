import uuid
from django.conf import settings
from django.db import models

class RecipeRevision(models.Model):
    """Approved planning recipe snapshot per plant and concrete SKU."""
    id=models.UUIDField(primary_key=True,default=uuid.uuid4,editable=False)
    plant=models.ForeignKey("core.Plant",on_delete=models.PROTECT,related_name="recipes")
    product=models.ForeignKey("catalog.Product",on_delete=models.PROTECT,related_name="recipes")
    version=models.PositiveIntegerField()
    active=models.BooleanField(default=True)
    ingredients=models.JSONField()
    reason=models.CharField(max_length=500)
    author=models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT)
    created_at=models.DateTimeField(auto_now_add=True)
    class Meta:
        ordering=["-version"]
        constraints=[models.UniqueConstraint(fields=["plant","product","version"],name="production_recipe_version_unique")]

class ProductionJob(models.Model):
    id=models.UUIDField(primary_key=True,default=uuid.uuid4,editable=False)
    order=models.ForeignKey("orders.Order",on_delete=models.PROTECT,related_name="production_jobs")
    recipe=models.ForeignKey(RecipeRevision,on_delete=models.PROTECT,related_name="jobs")
    quantity_m3=models.DecimalField(max_digits=15,decimal_places=3)
    produced_m3=models.DecimalField(max_digits=15,decimal_places=3,default=0)
    cancelled=models.BooleanField(default=False)
    version=models.PositiveIntegerField(default=1)
    request_id=models.UUIDField()
    reason=models.CharField(max_length=500)
    author=models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT)
    created_at=models.DateTimeField(auto_now_add=True)
    class Meta:
        ordering=["-created_at","id"]
        constraints=[
            models.UniqueConstraint(fields=["order","request_id"],name="production_job_request_unique"),
            models.CheckConstraint(condition=models.Q(quantity_m3__gt=0),name="production_job_positive"),
            models.CheckConstraint(condition=models.Q(produced_m3__gte=0,produced_m3__lte=models.F("quantity_m3")) & (models.Q(cancelled=False)|models.Q(produced_m3=0)),name="production_job_output_valid"),
        ]

class MaterialReservation(models.Model):
    job=models.ForeignKey(ProductionJob,on_delete=models.PROTECT,related_name="reservations")
    product=models.ForeignKey("catalog.Product",on_delete=models.PROTECT,related_name="material_reservations")
    quantity=models.DecimalField(max_digits=15,decimal_places=3)
    class Meta:
        ordering=["product_id"]
        constraints=[
            models.UniqueConstraint(fields=["job","product"],name="production_reservation_unique"),
            models.CheckConstraint(condition=models.Q(quantity__gt=0),name="production_reservation_positive"),
        ]

class ProductionBatch(models.Model):
    id=models.UUIDField(primary_key=True,default=uuid.uuid4,editable=False)
    job=models.ForeignKey(ProductionJob,on_delete=models.PROTECT,related_name="batches")
    plant=models.ForeignKey("core.Plant",on_delete=models.PROTECT,related_name="production_batches")
    reference=models.CharField(max_length=80)
    request_id=models.UUIDField()
    fingerprint=models.CharField(max_length=64)
    quantity_m3=models.DecimalField(max_digits=15,decimal_places=3)
    reason=models.CharField(max_length=500)
    author=models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT)
    created_at=models.DateTimeField(auto_now_add=True)
    class Meta:
        ordering=["-created_at","id"]
        constraints=[
            models.UniqueConstraint(fields=["plant","reference"],name="production_batch_reference_unique"),
            models.UniqueConstraint(fields=["job","request_id"],name="production_batch_request_unique"),
            models.CheckConstraint(condition=models.Q(quantity_m3__gt=0),name="production_batch_positive"),
        ]

class BatchInput(models.Model):
    batch=models.ForeignKey(ProductionBatch,on_delete=models.PROTECT,related_name="inputs")
    movement=models.OneToOneField("inventory.Movement",on_delete=models.PROTECT,related_name="production_input")
    class Meta:
        ordering=["id"]

class BatchVoid(models.Model):
    """Immutable cancellation of a mistakenly recorded, non-existent batch."""
    id=models.UUIDField(primary_key=True,default=uuid.uuid4,editable=False)
    batch=models.OneToOneField(ProductionBatch,on_delete=models.PROTECT,related_name="void_record")
    expected_version=models.PositiveIntegerField()
    reason=models.CharField(max_length=500)
    author=models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT)
    created_at=models.DateTimeField(auto_now_add=True)


class JobClosure(models.Model):
    """Immutable partial closure; does not change measured production or stock."""
    id=models.UUIDField(primary_key=True,default=uuid.uuid4,editable=False)
    job=models.OneToOneField(ProductionJob,on_delete=models.PROTECT,related_name="closure")
    expected_version=models.PositiveIntegerField()
    request_id=models.UUIDField()
    planned_m3=models.DecimalField(max_digits=15,decimal_places=3)
    produced_m3=models.DecimalField(max_digits=15,decimal_places=3)
    reason=models.CharField(max_length=500)
    author=models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT)
    created_at=models.DateTimeField(auto_now_add=True)
    class Meta:
        constraints=[
            models.CheckConstraint(condition=models.Q(produced_m3__gt=0,produced_m3__lt=models.F("planned_m3")),name="production_closure_partial"),
        ]


class BatchWasteObservation(models.Model):
    """Measured concrete waste evidence, not a stock or accounting posting."""
    id=models.UUIDField(primary_key=True,default=uuid.uuid4,editable=False)
    batch=models.OneToOneField(ProductionBatch,on_delete=models.PROTECT,related_name="waste_observation")
    request_id=models.UUIDField()
    expected_version=models.PositiveIntegerField()
    quantity_m3=models.DecimalField(max_digits=15,decimal_places=3)
    reference=models.CharField(max_length=80)
    reason=models.CharField(max_length=500)
    author=models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT)
    created_at=models.DateTimeField(auto_now_add=True)
    class Meta:
        constraints=[models.CheckConstraint(condition=models.Q(quantity_m3__gt=0),name="production_waste_positive")]


class RawWasteObservation(models.Model):
    """Measured raw material loss awaiting reconciliation; never a ledger movement."""
    id=models.UUIDField(primary_key=True,default=uuid.uuid4,editable=False)
    plant=models.ForeignKey("core.Plant",on_delete=models.PROTECT,related_name="raw_waste_observations")
    storage=models.ForeignKey("inventory.Storage",on_delete=models.PROTECT,related_name="raw_waste_observations")
    request_id=models.UUIDField()
    reference=models.CharField(max_length=80)
    quantity=models.DecimalField(max_digits=15,decimal_places=3)
    unit=models.CharField(max_length=8)
    reason=models.CharField(max_length=500)
    author=models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT)
    created_at=models.DateTimeField(auto_now_add=True)
    class Meta:
        ordering=["-created_at","id"]
        constraints=[
            models.CheckConstraint(condition=models.Q(quantity__gt=0),name="production_raw_waste_positive"),
            models.CheckConstraint(condition=models.Q(unit__in=["kg","t","m3"]),name="production_raw_waste_unit"),
            models.UniqueConstraint(fields=["plant","reference"],name="production_raw_waste_reference_unique"),
            models.UniqueConstraint(fields=["plant","request_id"],name="production_raw_waste_request_unique"),
        ]


class DirectCostEvidence(models.Model):
    """Documented non-material cost attributable to a single order; not accounting."""
    id=models.UUIDField(primary_key=True,default=uuid.uuid4,editable=False)
    plant=models.ForeignKey("core.Plant",on_delete=models.PROTECT,related_name="direct_cost_evidence")
    order=models.ForeignKey("orders.Order",on_delete=models.PROTECT,related_name="direct_cost_evidence")
    category=models.CharField(max_length=24)
    source=models.CharField(max_length=80)
    document=models.CharField(max_length=100)
    line_reference=models.CharField(max_length=40)
    amount=models.DecimalField(max_digits=24,decimal_places=2)
    order_version=models.PositiveIntegerField()
    request_id=models.UUIDField()
    reason=models.CharField(max_length=500)
    author=models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT)
    created_at=models.DateTimeField(auto_now_add=True)
    class Meta:
        ordering=["-created_at","id"]
        constraints=[
            models.CheckConstraint(condition=models.Q(amount__gt=0),name="production_direct_cost_positive"),
            models.CheckConstraint(condition=models.Q(category__in=["energy","labor","fuel","external_transport","direct_service"]),name="production_direct_cost_category"),
            models.UniqueConstraint(fields=["plant","source","document","line_reference"],name="production_direct_cost_source_line"),
            models.UniqueConstraint(fields=["plant","request_id"],name="production_direct_cost_request"),
        ]


class SharedCostEvidence(models.Model):
    """Documented expense of one plant for a period; pending, never allocated here."""
    id=models.UUIDField(primary_key=True,default=uuid.uuid4,editable=False)
    plant=models.ForeignKey("core.Plant",on_delete=models.PROTECT,related_name="shared_cost_evidence")
    category=models.CharField(max_length=24)
    period_start=models.DateField()
    period_end=models.DateField()
    source=models.CharField(max_length=80)
    document=models.CharField(max_length=100)
    line_reference=models.CharField(max_length=40)
    amount=models.DecimalField(max_digits=24,decimal_places=2)
    request_id=models.UUIDField()
    reason=models.CharField(max_length=500)
    author=models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT)
    created_at=models.DateTimeField(auto_now_add=True)
    class Meta:
        ordering=["-period_start","-created_at","id"]
        constraints=[
            models.CheckConstraint(condition=models.Q(amount__gt=0),name="production_shared_cost_positive"),
            models.CheckConstraint(condition=models.Q(category__in=["energy","labor","fuel","external_transport","direct_service","depreciation","overhead"]),name="production_shared_cost_category"),
            models.CheckConstraint(condition=models.Q(period_end__gt=models.F("period_start")),name="production_shared_cost_period"),
            models.UniqueConstraint(fields=["plant","source","document","line_reference"],name="production_shared_cost_source_line"),
            models.UniqueConstraint(fields=["plant","request_id"],name="production_shared_cost_request"),
        ]

class ZemanMonth(models.Model):
    """Reconciled monthly history for analytics and historical recipe estimates."""

    plant = models.ForeignKey("core.Plant", on_delete=models.PROTECT, related_name="zeman_months")
    month = models.DateField()
    fingerprint = models.CharField(max_length=64)
    quantity_m3 = models.DecimalField(max_digits=15, decimal_places=3)
    materials = models.JSONField()
    recipes = models.JSONField()
    imported_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["plant", "month"], name="zeman_month_plant_unique"),
        ]
