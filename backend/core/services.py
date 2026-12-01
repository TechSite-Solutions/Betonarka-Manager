"""Organization-scoped writes. Call these services, not model writes, from future APIs."""
from django.core.exceptions import PermissionDenied, ValidationError
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.db import transaction
from .models import AuditEvent, Grant, Membership, ModuleState, Organization, Plant

PERMISSIONS = frozenset({"plants.manage", "members.manage", "modules.manage", "audit.view"})
OPTIONAL_MODULES = frozenset({"crm", "catalog", "pricing", "orders", "dispatch", "transport", "production", "inventory", "invoicing", "payments", "documents", "shop", "analytics", "integrations", "employees"})

# Prerequisites for operational features; activation is not a claim of implementation.
MODULE_DEPENDENCIES = {
    "pricing": {"catalog"}, "orders": {"crm", "catalog"},
    "dispatch": {"orders"}, "transport": {"orders"},
    "production": {"catalog"}, "inventory": {"catalog"},
    "invoicing": {"orders", "documents"}, "payments": {"invoicing"},
    "shop": {"orders", "pricing"}, "analytics": {"orders"},
}

def membership_for(user, organization):
    if not getattr(user, "is_authenticated", False) or not user.is_active:
        return None
    return Membership.objects.filter(organization=organization, user=user, active=True).first()

def is_owner(user, organization):
    member = membership_for(user, organization)
    return bool(member and member.role == Membership.Role.OWNER and organization.owner_id == user.pk)

def has_permission(user, organization, permission):
    if permission not in PERMISSIONS:
        return False
    if is_owner(user, organization):
        return True
    member = membership_for(user, organization)
    return bool(member and member.role != Membership.Role.OWNER and member.grants.filter(permission=permission).exists())

def require(user, organization, permission):
    if not has_permission(user, organization, permission):
        raise PermissionDenied("Nedostatečné oprávnění.")

def _audit(org, actor, action, obj, before=None, after=None, reason=""):
    AuditEvent.objects.create(organization=org, actor=actor, action=action,
        object_type=obj._meta.model_name, object_id=str(obj.pk),
        before=before or {}, after=after or {}, reason=reason)

@transaction.atomic
def create_organization(owner, name):
    if not owner.is_active:
        raise PermissionDenied("Neaktivní účet.")
    if not name.strip():
        raise ValidationError("Název je povinný.")
    org = Organization.objects.create(name=name.strip(), owner=owner)
    Membership.objects.create(organization=org, user=owner, role=Membership.Role.OWNER)
    _audit(org, owner, "organization.created", org, after={"name": org.name})
    return org

@transaction.atomic
def add_member(actor, org, user, role=Membership.Role.STAFF, permissions=()):
    org = Organization.objects.select_for_update().get(pk=org.pk)
    require(actor, org, "members.manage")
    permissions = set(permissions)
    if not permissions <= PERMISSIONS or role not in {Membership.Role.STAFF, Membership.Role.DEPUTY}:
        raise ValidationError("Neplatná role nebo oprávnění.")
    if not is_owner(actor, org):
        # Delegates may onboard staff, but cannot confer management powers.
        if role != Membership.Role.STAFF or permissions or user.pk == actor.pk:
            raise PermissionDenied("Delegování vyžaduje souhlas majitele.")
    if Membership.objects.filter(organization=org, user=user).exists():
        raise ValidationError("Členství již existuje.")
    member = Membership.objects.create(organization=org, user=user, role=role)
    Grant.objects.bulk_create([Grant(membership=member, permission=p) for p in sorted(permissions)])
    _audit(org, actor, "membership.created", member, after={"role": role, "permissions": sorted(permissions)})
    return member

@transaction.atomic
def change_member(actor, org, member_id, *, active, role, permissions, reason):
    org = Organization.objects.select_for_update().get(pk=org.pk)
    if not is_owner(actor, org):
        raise PermissionDenied("Pouze majitel může měnit oprávnění.")
    if not reason.strip():
        raise ValidationError("Důvod změny je povinný.")
    member = Membership.objects.select_for_update().filter(pk=member_id, organization=org).first()
    if member is None:
        raise ValidationError("Člen nenalezen.")
    permissions = set(permissions)
    if member.user_id == org.owner_id or member.role == Membership.Role.OWNER:
        raise PermissionDenied("Účet majitele nelze touto operací změnit.")
    if role not in {Membership.Role.STAFF, Membership.Role.DEPUTY} or not permissions <= PERMISSIONS:
        raise ValidationError("Neplatná role nebo oprávnění.")
    before = {"active": member.active, "role": member.role, "permissions": sorted(member.grants.values_list("permission", flat=True))}
    member.active = active
    member.role = role
    member.save(update_fields=["active", "role"])
    member.grants.all().delete()
    Grant.objects.bulk_create([Grant(membership=member, permission=p) for p in sorted(permissions)])
    _audit(org, actor, "membership.changed", member, before=before,
        after={"active": active, "role": role, "permissions": sorted(permissions)}, reason=reason)
    return member

@transaction.atomic
def create_plant(actor, org, name):
    org = Organization.objects.select_for_update().get(pk=org.pk)
    require(actor, org, "plants.manage")
    if not name.strip():
        raise ValidationError("Název je povinný.")
    plant = Plant.objects.create(organization=org, name=name.strip())
    _audit(org, actor, "plant.created", plant, after={"name": plant.name})
    return plant

@transaction.atomic
def set_module(actor, org, key, enabled, reason):
    org = Organization.objects.select_for_update().get(pk=org.pk)
    require(actor, org, "modules.manage")
    if key not in OPTIONAL_MODULES or not reason.strip():
        raise ValidationError("Neplatný modul nebo chybějící důvod.")
    active = set(ModuleState.objects.filter(organization=org, enabled=True).values_list("key", flat=True))
    if enabled and not MODULE_DEPENDENCIES.get(key, set()) <= active:
        raise ValidationError("Nejprve zapněte požadované moduly.")
    if not enabled and any(key in MODULE_DEPENDENCIES.get(m, set()) for m in active):
        raise ValidationError("Nejprve vypněte závislé moduly.")
    state, _ = ModuleState.objects.get_or_create(organization=org, key=key)
    before = {"enabled": state.enabled}
    state.enabled = enabled
    state.save(update_fields=["enabled"])
    _audit(org, actor, "module.changed", state, before=before, after={"key": key, "enabled": enabled}, reason=reason)
    return state

@transaction.atomic
def create_staff_account(actor, org, username, password, role, permissions):
    """Local onboarding for a NEW account. Never attach an existing account by name."""
    org = Organization.objects.select_for_update().get(pk=org.pk)
    require(actor, org, "members.manage")
    if not is_owner(actor, org) and (role != Membership.Role.STAFF or permissions):
        raise PermissionDenied("Delegování vyžaduje souhlas majitele.")
    User = get_user_model()
    if User.objects.filter(username__iexact=username).exists():
        raise ValidationError("Uživatelské jméno nelze použít.")
    user = User(username=username)
    user.full_clean(exclude=["password"])
    validate_password(password, user)
    user.set_password(password)
    user.save()
    return add_member(actor, org, user, role, permissions)
