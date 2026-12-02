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
    version = models.PositiveIntegerField(default=1)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    class Meta:
        ordering = ["scheduled_at","id"]
        indexes = [models.Index(fields=["organization","plant","scheduled_at"],name="orders_org_plant_time_idx")]
