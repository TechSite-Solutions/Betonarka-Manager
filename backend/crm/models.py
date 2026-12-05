import uuid
from django.conf import settings
from django.db import models
from django.db.models import Q

class Customer(models.Model):
    class Kind(models.TextChoices):
        COMPANY = "company", "Firma / podnikatel"
        PERSON = "person", "Soukromá osoba"
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey("core.Organization", on_delete=models.PROTECT, related_name="customers")
    code = models.CharField(max_length=32, editable=False)
    kind = models.CharField(max_length=16, choices=Kind.choices)
    name = models.CharField(max_length=200)
    ico = models.CharField(max_length=8, blank=True)
    dic = models.CharField(max_length=32, blank=True)
    phone = models.CharField(max_length=64, blank=True)
    phone_search = models.CharField(max_length=64, blank=True, editable=False)
    email = models.EmailField(blank=True)
    billing_address = models.CharField(max_length=500, blank=True)
    active = models.BooleanField(default=True)
    version = models.PositiveIntegerField(default=1)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    class Meta:
        ordering = ["name", "id"]
        constraints = [
            models.UniqueConstraint(fields=["organization","code"], name="crm_unique_customer_code"),
            models.UniqueConstraint(fields=["organization","ico"], condition=~Q(ico=""), name="crm_unique_customer_ico"),
        ]
        indexes = [models.Index(fields=["organization","active","name"], name="crm_org_active_name_idx")]

class Contact(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    customer = models.ForeignKey(Customer, on_delete=models.PROTECT, related_name="contacts")
    name = models.CharField(max_length=200)
    phone = models.CharField(max_length=64, blank=True)
    phone_search = models.CharField(max_length=64, blank=True, editable=False)
    email = models.EmailField(blank=True)

class Site(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    customer = models.ForeignKey(Customer, on_delete=models.PROTECT, related_name="sites")
    name = models.CharField(max_length=200)
    address = models.CharField(max_length=500)

class InternalNote(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    customer = models.ForeignKey(Customer, on_delete=models.PROTECT, related_name="internal_notes")
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    text = models.TextField(max_length=2000)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        ordering = ["-created_at","id"]

class CommercialTerms(models.Model):
    """Append-only revision of customer-wide terms; not an invoice or product price."""
    customer = models.ForeignKey(Customer, on_delete=models.PROTECT, related_name="commercial_terms")
    version = models.PositiveIntegerField()
    discount_kind = models.CharField(max_length=16, choices=[("none","Bez slevy"),("percent","Procenta"),("fixed","Kč")], default="none")
    discount_value = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    payment_days = models.PositiveSmallIntegerField(null=True, blank=True)
    credit_limit = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    rating = models.PositiveSmallIntegerField(null=True, blank=True)
    tier = models.CharField(max_length=16, choices=[("new","Nový zákazník"),("standard","Standard"),("silver","Silver"),("gold","Gold"),("vip","VIP")], default="new")
    priority = models.BooleanField(default=False)
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    reason = models.CharField(max_length=500)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        ordering = ["-version"]
        constraints = [
            models.UniqueConstraint(fields=["customer","version"], name="crm_unique_terms_version"),
            models.CheckConstraint(condition=Q(discount_value__gte=0), name="crm_terms_discount_positive"),
            models.CheckConstraint(condition=Q(discount_kind="none",discount_value=0)|Q(discount_kind="percent",discount_value__lte=100)|Q(discount_kind="fixed"),name="crm_terms_discount_valid"),
            models.CheckConstraint(condition=Q(rating__isnull=True)|Q(rating__gte=1,rating__lte=5),name="crm_terms_rating_valid"),
            models.CheckConstraint(condition=Q(credit_limit__isnull=True)|Q(credit_limit__gte=0),name="crm_terms_credit_valid"),
            models.CheckConstraint(condition=Q(payment_days__isnull=True)|Q(payment_days__lte=365),name="crm_terms_payment_valid"),
        ]


class PaymentStatusSnapshot(models.Model):
    """Derived payment statuses from one verified, complete receivables export."""

    organization = models.ForeignKey("core.Organization", on_delete=models.PROTECT)
    as_of = models.DateField()
    fingerprint = models.CharField(max_length=64)
    statuses = models.JSONField()
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-as_of", "-id"]
        constraints = [
            models.UniqueConstraint(fields=["organization", "as_of", "fingerprint"], name="crm_payment_status_replay"),
        ]
