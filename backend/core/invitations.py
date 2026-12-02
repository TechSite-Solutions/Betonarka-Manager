"""Invitation secrets are returned once and never stored in plain text."""
import hashlib
import secrets
from datetime import timedelta
from django.contrib.auth import get_user_model
from django.contrib.auth.validators import UnicodeUsernameValidator
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils import timezone
from .models import Invitation, Membership, Organization
from .services import PERMISSIONS, PLANT_PERMISSIONS, _audit, create_staff_account, is_owner, require, validate_plant_scope

def digest(token):
    return hashlib.sha256(token.encode("utf-8")).hexdigest()

def validate_grant(actor, org, role, permissions):
    require(actor, org, "members.manage")
    if role not in {Membership.Role.STAFF, Membership.Role.DEPUTY} or not set(permissions) <= PERMISSIONS:
        raise ValidationError("Neplatná role nebo oprávnění.")
    if not is_owner(actor, org) and (role != Membership.Role.STAFF or permissions):
        raise PermissionDenied("Delegování vyžaduje souhlas majitele.")

@transaction.atomic
def issue(actor, org, username, role, permissions, *, all_plants=None, plant_ids=()):
    org = Organization.objects.select_for_update().get(pk=org.pk)
    validate_grant(actor, org, role, permissions)
    if all_plants is None:
        all_plants = bool(set(permissions) - PLANT_PERMISSIONS)
    if all_plants and not is_owner(actor, org):
        raise PermissionDenied("Přístup ke všem betonárnám uděluje majitel.")
    plant_ids = validate_plant_scope(org, all_plants, plant_ids, permissions)
    username = username.strip()
    UnicodeUsernameValidator()(username)
    if not username or len(username) > 150 or get_user_model().objects.filter(username__iexact=username).exists():
        raise ValidationError("Uživatelské jméno nelze použít.")
    now = timezone.now()
    if Invitation.objects.filter(organization=org, username__iexact=username,
            consumed_at__isnull=True, revoked_at__isnull=True, expires_at__gt=now).exists():
        raise ValidationError("Platná pozvánka již existuje. Nejprve ji zrušte.")
    token = secrets.token_urlsafe(32)
    invitation = Invitation.objects.create(organization=org, created_by=actor, username=username,
        role=role, permissions=sorted(set(permissions)), all_plants=all_plants, plant_ids=plant_ids, token_digest=digest(token),
        expires_at=now + timedelta(hours=24))
    _audit(org, actor, "invitation.created", invitation, after={
        "username": username, "role": role, "permissions": invitation.permissions,
        "all_plants": all_plants, "plant_ids": plant_ids, "expires_at": invitation.expires_at.isoformat()})
    return invitation, token

@transaction.atomic
def revoke(actor, org, invitation_id):
    org = Organization.objects.select_for_update().get(pk=org.pk)
    require(actor, org, "members.manage")
    invitation = Invitation.objects.select_for_update().filter(organization=org, pk=invitation_id).first()
    if invitation is None or (not is_owner(actor, org) and invitation.created_by_id != actor.pk):
        raise ValidationError("Pozvánka nenalezena.")
    if invitation.consumed_at or invitation.revoked_at:
        raise ValidationError("Pozvánka již není aktivní.")
    invitation.revoked_at = timezone.now()
    invitation.save(update_fields=["revoked_at"])
    _audit(org, actor, "invitation.revoked", invitation, after={"revoked": True})
    return invitation

@transaction.atomic
def accept(token, password):
    if not isinstance(token, str) or not 32 <= len(token) <= 128:
        raise ValidationError("Pozvánka je neplatná nebo vypršela.")
    token_digest = digest(token)
    org_id = Invitation.objects.filter(token_digest=token_digest).values_list("organization_id", flat=True).first()
    if org_id is None:
        raise ValidationError("Pozvánka je neplatná nebo vypršela.")
    org = Organization.objects.select_for_update().get(pk=org_id)
    invitation = Invitation.objects.select_for_update().select_related("created_by").get(token_digest=token_digest)
    if invitation.revoked_at or invitation.consumed_at or invitation.expires_at <= timezone.now():
        raise ValidationError("Pozvánka je neplatná nebo vypršela.")
    # Recheck inviter's present authority; revocation of management rights invalidates redemption.
    try:
        validate_grant(invitation.created_by, org, invitation.role, invitation.permissions)
        if invitation.all_plants and not is_owner(invitation.created_by, org):
            raise PermissionDenied()
    except PermissionDenied as exc:
        raise ValidationError("Pozvánka již není platná.") from exc
    member = create_staff_account(invitation.created_by, org, invitation.username, password,
        invitation.role, invitation.permissions, all_plants=invitation.all_plants, plant_ids=invitation.plant_ids)
    invitation.consumed_at = timezone.now()
    invitation.save(update_fields=["consumed_at"])
    _audit(org, member.user, "invitation.accepted", invitation, after={"membership_id": member.pk})
    return member
