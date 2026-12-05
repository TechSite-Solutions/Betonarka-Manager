import uuid
from django.conf import settings
from django.contrib.auth.models import AbstractUser
from django.db import models

class User(AbstractUser):
    """Individual account; business permissions are organization-scoped."""

class Organization(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=200)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="owned_organizations")

class Plant(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(Organization, on_delete=models.PROTECT, related_name="plants")
    name = models.CharField(max_length=200)
    timezone = models.CharField(max_length=64, default="Europe/Prague")

class Membership(models.Model):
    class Role(models.TextChoices):
        OWNER = "owner", "Majitel"
        DEPUTY = "deputy", "Zástupce"
        STAFF = "staff", "Zaměstnanec"
    organization = models.ForeignKey(Organization, on_delete=models.PROTECT, related_name="memberships")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="memberships")
    role = models.CharField(max_length=16, choices=Role.choices, default=Role.STAFF)
    active = models.BooleanField(default=True)
    all_plants = models.BooleanField(default=True)
    class Meta:
        constraints = [models.UniqueConstraint(fields=["organization", "user"], name="unique_org_member")]

class Grant(models.Model):
    membership = models.ForeignKey(Membership, on_delete=models.CASCADE, related_name="grants")
    permission = models.CharField(max_length=80)
    class Meta:
        constraints = [models.UniqueConstraint(fields=["membership", "permission"], name="unique_member_permission")]

class ModuleState(models.Model):
    organization = models.ForeignKey(Organization, on_delete=models.PROTECT)
    key = models.CharField(max_length=64)
    enabled = models.BooleanField(default=False)
    class Meta:
        constraints = [models.UniqueConstraint(fields=["organization", "key"], name="unique_org_module")]

class AuditEvent(models.Model):
    organization = models.ForeignKey(Organization, on_delete=models.PROTECT, related_name="audit_events")
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    action = models.CharField(max_length=80)
    object_type = models.CharField(max_length=80)
    object_id = models.CharField(max_length=100)
    before = models.JSONField(default=dict)
    after = models.JSONField(default=dict)
    reason = models.CharField(max_length=500, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        ordering = ["-created_at", "-pk"]
        indexes = [models.Index(fields=["organization", "-created_at"], name="audit_org_time_idx")]

class Invitation(models.Model):
    """Single-use bearer invitation. Store only a hash of the secret."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(Organization, on_delete=models.PROTECT, related_name="invitations")
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    username = models.CharField(max_length=150)
    role = models.CharField(max_length=16, choices=Membership.Role.choices, default=Membership.Role.STAFF)
    permissions = models.JSONField(default=list)
    all_plants = models.BooleanField(default=False)
    plant_ids = models.JSONField(default=list)
    token_digest = models.CharField(max_length=64, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
    consumed_at = models.DateTimeField(null=True, blank=True)
    revoked_at = models.DateTimeField(null=True, blank=True)
    class Meta:
        ordering = ["-created_at"]

class PlantAccess(models.Model):
    membership = models.ForeignKey(Membership, on_delete=models.CASCADE, related_name="plant_access")
    plant = models.ForeignKey(Plant, on_delete=models.PROTECT)
    class Meta:
        constraints = [models.UniqueConstraint(fields=["membership", "plant"], name="unique_member_plant")]

class AuthThrottle(models.Model):
    key = models.CharField(primary_key=True, max_length=64, serialize=False)
    window_start = models.DateTimeField(db_index=True)
    attempts = models.PositiveIntegerField(default=0)

class MFADevice(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="mfa_device")
    secret_encrypted = models.TextField()
    last_step = models.BigIntegerField(default=-1)
    recovery_digests = models.JSONField(default=list)
    created_at = models.DateTimeField(auto_now_add=True)


class UserAction(models.Model):
    """Append-only HTTP outcome metadata. Request bodies and secrets do not belong here."""

    organization = models.ForeignKey(Organization, null=True, on_delete=models.PROTECT)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.PROTECT)
    method = models.CharField(max_length=8)
    route = models.CharField(max_length=180)
    status = models.PositiveSmallIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-pk"]
        indexes = [models.Index(fields=["organization", "actor", "-id"], name="core_user_action_history")]
