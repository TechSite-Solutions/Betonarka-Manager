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
