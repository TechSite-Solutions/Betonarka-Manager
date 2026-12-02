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

class Supplier(models.Model):
    id=models.UUIDField(primary_key=True,default=uuid.uuid4,editable=False)
    plant=models.ForeignKey("core.Plant",on_delete=models.PROTECT,related_name="suppliers")
    name=models.CharField(max_length=200)
    ico=models.CharField(max_length=8,blank=True)
    contact=models.CharField(max_length=250,blank=True)
    active=models.BooleanField(default=True)
    version=models.PositiveIntegerField(default=1)
    class Meta:
        ordering=["name","id"]
        constraints=[models.UniqueConstraint(fields=["plant","ico"],condition=~Q(ico=""),name="inventory_supplier_ico_unique")]

class PurchaseReceipt(models.Model):
    id=models.UUIDField(primary_key=True,default=uuid.uuid4,editable=False)
    supplier=models.ForeignKey(Supplier,on_delete=models.PROTECT,related_name="receipts")
    movement=models.OneToOneField(Movement,on_delete=models.PROTECT,related_name="purchase_receipt")
    document=models.CharField(max_length=100)
    line_reference=models.CharField(max_length=40)
    unit_price=models.DecimalField(max_digits=15,decimal_places=4)
    net_total=models.DecimalField(max_digits=24,decimal_places=2)
    supplier_snapshot=models.JSONField()
    fingerprint=models.CharField(max_length=64)
    request_id=models.UUIDField()
    author=models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT)
    created_at=models.DateTimeField(auto_now_add=True)
    class Meta:
        ordering=["-created_at","id"]
        constraints=[
            models.UniqueConstraint(fields=["supplier","document","line_reference"],name="inventory_purchase_document_line"),
            models.UniqueConstraint(fields=["supplier","request_id"],name="inventory_purchase_request"),
            models.CheckConstraint(condition=Q(unit_price__gte=0,net_total__gte=0),name="inventory_purchase_nonnegative"),
        ]

class ValuationEvent(models.Model):
    """Append-only management valuation of a plant's pooled material stock."""
    id=models.UUIDField(primary_key=True,default=uuid.uuid4,editable=False)
    plant=models.ForeignKey("core.Plant",on_delete=models.PROTECT,related_name="valuation_events")
    product=models.ForeignKey("catalog.Product",on_delete=models.PROTECT,related_name="valuation_events")
    movement=models.OneToOneField(Movement,on_delete=models.PROTECT,null=True,blank=True,related_name="valuation")
    sequence=models.PositiveIntegerField()
    quantity=models.DecimalField(max_digits=24,decimal_places=3,null=True)
    value=models.DecimalField(max_digits=34,decimal_places=2,null=True)
    issue_cost=models.DecimalField(max_digits=34,decimal_places=2,null=True)
    method=models.CharField(max_length=32)
    reason=models.CharField(max_length=500)
    author=models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT)
    created_at=models.DateTimeField(auto_now_add=True)
    class Meta:
        ordering=["-sequence"]
        constraints=[
            models.UniqueConstraint(fields=["plant","product","sequence"],name="inventory_valuation_sequence"),
            models.CheckConstraint(condition=(Q(quantity__isnull=True)|Q(quantity__gte=0))&(Q(value__isnull=True)|Q(quantity__isnull=False,value__gte=0))&(Q(issue_cost__isnull=True)|Q(issue_cost__gte=0)),name="inventory_valuation_valid"),
        ]


class PurchaseCorrectionEvidence(models.Model):
    """Pending evidence, not an inventory or financial correction."""
    id=models.UUIDField(primary_key=True,default=uuid.uuid4,editable=False)
    receipt=models.OneToOneField(PurchaseReceipt,on_delete=models.PROTECT,related_name="correction_evidence")
    kind=models.CharField(max_length=24)
    document=models.CharField(max_length=100)
    line_reference=models.CharField(max_length=40)
    quantity=models.DecimalField(max_digits=15,decimal_places=3,null=True)
    net_delta=models.DecimalField(max_digits=24,decimal_places=2,null=True)
    unit=models.CharField(max_length=8)
    reason=models.CharField(max_length=500)
    request_id=models.UUIDField()
    author=models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT)
    created_at=models.DateTimeField(auto_now_add=True)
    class Meta:
        constraints=[models.CheckConstraint(condition=(Q(kind="physical_return",quantity__isnull=False,quantity__gt=0,net_delta__isnull=True)|Q(kind="price_only",quantity__isnull=True,net_delta__isnull=False)&~Q(net_delta=0)|Q(kind="erroneous_receipt",quantity__isnull=True,net_delta__isnull=True)),name="inventory_correction_evidence_shape")]
