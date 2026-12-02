import uuid
from django.conf import settings
from django.db import models
from django.db.models import Q

KINDS=[("silo","Silo"),("tank","Nádrž"),("yard","Venkovní sklad"),("warehouse","Sklad")]
MOVEMENTS=[("count","Inventura"),("receipt","Příjem"),("issue","Výdej"),("reversal","Storno pohybu")]

class Storage(models.Model):
    id=models.UUIDField(primary_key=True,default=uuid.uuid4,editable=False)
    plant=models.ForeignKey("core.Plant",on_delete=models.PROTECT,related_name="storages")
    product=models.ForeignKey("catalog.Product",on_delete=models.PROTECT,related_name="storages")
    code=models.CharField(max_length=40)
    name=models.CharField(max_length=200)
    kind=models.CharField(max_length=16,choices=KINDS)
    capacity=models.DecimalField(max_digits=15,decimal_places=3,null=True,blank=True)
    class Meta:
        ordering=["code","id"]
        constraints=[
            models.UniqueConstraint(fields=["plant","code"],name="inventory_storage_code_unique"),
            models.CheckConstraint(condition=Q(capacity__isnull=True)|Q(capacity__gt=0),name="inventory_capacity_positive"),
        ]

class Movement(models.Model):
    id=models.UUIDField(primary_key=True,default=uuid.uuid4,editable=False)
    storage=models.ForeignKey(Storage,on_delete=models.PROTECT,related_name="movements")
    sequence=models.PositiveIntegerField()
    request_id=models.UUIDField()
    kind=models.CharField(max_length=16,choices=MOVEMENTS)
    delta=models.DecimalField(max_digits=15,decimal_places=3)
    balance=models.DecimalField(max_digits=15,decimal_places=3)
    reverses=models.OneToOneField("self",on_delete=models.PROTECT,null=True,blank=True,related_name="reversal")
    reason=models.CharField(max_length=500)
    author=models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT)
    created_at=models.DateTimeField(auto_now_add=True)
    class Meta:
        ordering=["-sequence"]
        constraints=[
            models.UniqueConstraint(fields=["storage","sequence"],name="inventory_sequence_unique"),
            models.UniqueConstraint(fields=["storage","request_id"],name="inventory_request_unique"),
            models.CheckConstraint(condition=Q(balance__gte=0),name="inventory_balance_nonnegative"),
            models.CheckConstraint(condition=Q(kind="count",reverses__isnull=True)|Q(kind="receipt",delta__gt=0,reverses__isnull=True)|Q(kind="issue",delta__lt=0,reverses__isnull=True)| (Q(kind="reversal",reverses__isnull=False)&~Q(delta=0)),name="inventory_movement_valid"),
        ]
