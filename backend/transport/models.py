import uuid
from django.conf import settings
from django.db import models
from django.db.models import Q, F

class Resource(models.Model):
    class Kind(models.TextChoices):
        MIXER = "mixer", "Autodomíchávač"
        DRIVER = "driver", "Řidič"
        PUMP = "pump", "Čerpadlo"
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    plant = models.ForeignKey("core.Plant", on_delete=models.PROTECT, related_name="transport_resources")
    code = models.CharField(max_length=40)
    name = models.CharField(max_length=200)
    kind = models.CharField(max_length=16, choices=Kind.choices)
    capacity_m3 = models.DecimalField(max_digits=7, decimal_places=3, null=True, blank=True)
    boom_m = models.DecimalField(max_digits=5, decimal_places=1, null=True, blank=True)
    active = models.BooleanField(default=True)
    version = models.PositiveIntegerField(default=1)
    class Meta:
        ordering = ["kind","name","id"]
        constraints = [
            models.UniqueConstraint(fields=["plant","code"],name="transport_plant_code_unique"),
            models.CheckConstraint(condition=Q(kind="mixer",capacity_m3__gt=0,capacity_m3__isnull=False,boom_m__isnull=True)|Q(kind="driver",capacity_m3__isnull=True,boom_m__isnull=True)|Q(kind="pump",capacity_m3__isnull=True,boom_m__gt=0,boom_m__isnull=False),name="transport_resource_specs"),
        ]

class Trip(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    order = models.ForeignKey("orders.Order", on_delete=models.PROTECT, related_name="trips")
    mixer = models.ForeignKey(Resource,on_delete=models.PROTECT,related_name="mixer_trips")
    driver = models.ForeignKey(Resource,on_delete=models.PROTECT,related_name="driver_trips")
    pump = models.ForeignKey(Resource,on_delete=models.PROTECT,related_name="pump_trips",null=True,blank=True)
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField()
    quantity_m3 = models.DecimalField(max_digits=7,decimal_places=3)
    cancelled = models.BooleanField(default=False)
    version = models.PositiveIntegerField(default=1)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        ordering = ["starts_at","id"]
        indexes = [models.Index(fields=["order","cancelled","starts_at"],name="transport_order_time_idx")]
        constraints = [
            models.CheckConstraint(condition=Q(ends_at__gt=F("starts_at")),name="transport_trip_interval"),
            models.CheckConstraint(condition=Q(quantity_m3__gt=0),name="transport_trip_positive"),
        ]
