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
