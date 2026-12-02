import uuid
from django.conf import settings
from django.db import models

class Order(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft", "Rozpracováno"
        PLANNED = "planned", "Interně naplánováno"
        CANCELLED = "cancelled", "Zrušeno"
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey("core.Organization",on_delete=models.PROTECT,related_name="orders")
    plant = models.ForeignKey("core.Plant",on_delete=models.PROTECT,related_name="orders")
    calculation = models.OneToOneField("catalog.Calculation",on_delete=models.PROTECT,related_name="order")
    scheduled_at = models.DateTimeField()
    delivery = models.JSONField()
    status = models.CharField(max_length=16,choices=Status.choices,default=Status.DRAFT)
    confirmed_at = models.DateTimeField(null=True, blank=True)
    confirmed_by = models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT,null=True,blank=True,related_name="confirmed_orders")
    version = models.PositiveIntegerField(default=1)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    class Meta:
        ordering = ["scheduled_at","id"]
        constraints = [models.CheckConstraint(condition=models.Q(confirmed_at__isnull=True,confirmed_by__isnull=True)|models.Q(confirmed_at__isnull=False,confirmed_by__isnull=False,status="planned"),name="orders_confirmation_valid")]
        indexes = [models.Index(fields=["organization","plant","scheduled_at"],name="orders_org_plant_time_idx")]
