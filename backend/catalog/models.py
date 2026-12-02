import uuid
from django.conf import settings
from django.db import models
from django.db.models import Q

CATEGORIES = [("concrete","Beton"),("screed","Potěr"),("material","Materiál"),("precast","Betonové výrobky"),("transport","Doprava"),("pump","Čerpání"),("service","Služba"),("other","Ostatní")]
UNITS = [("m3","m³"),("t","t"),("kg","kg"),("ks","ks"),("hod","hod"),("km","km"),("trip","jízda"),("prms","PRMS")]

class Product(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey("core.Organization",on_delete=models.PROTECT,related_name="products")
    sku = models.CharField(max_length=40)
    name = models.CharField(max_length=200)
    category = models.CharField(max_length=16,choices=CATEGORIES)
    unit = models.CharField(max_length=8,choices=UNITS)
    active = models.BooleanField(default=True)
    version = models.PositiveIntegerField(default=1)
    class Meta:
        ordering = ["name","id"]
        constraints = [models.UniqueConstraint(fields=["organization","sku"],name="catalog_unique_org_sku")]

class PriceRevision(models.Model):
    """Net CZK/unit. NULL customer = base list; NULL price = withdraw this rule."""
    product = models.ForeignKey(Product,on_delete=models.PROTECT,related_name="price_revisions")
    customer = models.ForeignKey("crm.Customer",on_delete=models.PROTECT,null=True,blank=True,related_name="product_prices")
    version = models.PositiveIntegerField()
    unit_price = models.DecimalField(max_digits=12,decimal_places=2,null=True,blank=True)
    reason = models.CharField(max_length=500)
    author = models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        ordering = ["-version"]
        constraints = [
            models.UniqueConstraint(fields=["product","version"],condition=Q(customer__isnull=True),name="catalog_unique_base_revision"),
            models.UniqueConstraint(fields=["product","customer","version"],condition=Q(customer__isnull=False),name="catalog_unique_customer_revision"),
            models.CheckConstraint(condition=Q(unit_price__isnull=True)|Q(unit_price__gte=0),name="catalog_price_nonnegative"),
        ]

class Calculation(models.Model):
    """Immutable net-price quotation snapshot; not a confirmed order."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey("core.Organization",on_delete=models.PROTECT,related_name="calculations")
    customer = models.ForeignKey("crm.Customer",on_delete=models.PROTECT,related_name="calculations")
    author = models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT)
    request_id = models.UUIDField()
    fingerprint = models.CharField(max_length=64)
    snapshot = models.JSONField()
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        ordering = ["-created_at","id"]
        constraints = [models.UniqueConstraint(fields=["organization","request_id"],name="catalog_unique_calc_request")]
