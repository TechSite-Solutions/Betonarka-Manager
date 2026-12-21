"""Tenant-scoped administration API. No public registration or global user search."""
import json
import math
from django.conf import settings
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError
from django.http import JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_http_methods, require_GET
from .models import Organization, Membership, ModuleState, AuditEvent
from .services import (membership_for, require, is_owner, create_staff_account,
    change_member, create_plant, set_module, set_plant_scope, OPTIONAL_MODULES, MODULE_DEPENDENCIES)

def scoped(request, organization_id):
    if not request.user.is_authenticated:
        return None, JsonResponse({"error": "Přihlášení je vyžadováno."}, status=401)
    org = Organization.objects.filter(pk=organization_id).first()
    if org is None or membership_for(request.user, org) is None:
        return None, JsonResponse({"error": "Nenalezeno."}, status=404)
    return org, None

def body(request):
    if len(request.body) > 16000:
        raise ValidationError("Příliš velký požadavek.")
    try:
        data = json.loads(request.body)
        if not isinstance(data, dict):
            raise ValueError()
        # JSON escapes can decode into characters PostgreSQL text and UTF-8
        # cannot represent. Reject them before hashing or database writes.
        # Bound decoded nesting independently of the interpreter recursion limit.
        pending = [(data, 0)]
        while pending:
            value, depth = pending.pop()
            if depth > 32:
                raise ValueError()
            if isinstance(value, dict):
                pending.extend((key, depth + 1) for key in value)
                pending.extend((item, depth + 1) for item in value.values())
            elif isinstance(value, list):
                pending.extend((item, depth + 1) for item in value)
            elif isinstance(value, str):
                if "\x00" in value:
                    raise ValueError()
                value.encode("utf-8", errors="strict")
            elif isinstance(value, float) and not math.isfinite(value):
                raise ValueError()
        return data
    except (ValueError, RecursionError):
        raise ValidationError("Neplatná data.")

def string(data, key, limit):
    value = data.get(key)
    if not isinstance(value, str) or not value.strip() or len(value) > limit:
        raise ValidationError("Neplatné nebo chybějící pole: " + key)
    return value.strip()

def boolean(data, key):
    value = data.get(key)
    if type(value) is not bool:
        raise ValidationError("Neplatné pole: " + key)
    return value

def permissions(data):
    value = data.get("permissions")
    if not isinstance(value, list) or len(value) > 100 or not all(isinstance(p, str) for p in value):
        raise ValidationError("Neplatná oprávnění.")
    return value

def fail(exc):
    if isinstance(exc, PermissionDenied):
        return JsonResponse({"error": "Nedostatečné oprávnění."}, status=403)
    if isinstance(exc, IntegrityError):
        return JsonResponse({"error": "Záznam nelze uložit."}, status=409)
    return JsonResponse({"error": "; ".join(exc.messages)}, status=400)

def member_json(m):
    return {"id": m.pk, "username": m.user.username, "role": m.role,
        "active": m.active, "all_plants": m.all_plants, "plant_ids": sorted(str(p.plant_id) for p in m.plant_access.all()), "permissions": sorted(g.permission for g in m.grants.all())}

@never_cache
@csrf_protect
@require_http_methods(["GET", "POST"])
def members(request, organization_id):
    org, error = scoped(request, organization_id)
    if error is not None:
        return error
    try:
        require(request.user, org, "members.manage")
        if request.method == "GET":
            rows = org.memberships.select_related("user").prefetch_related("grants", "plant_access").order_by("user__username")[:200]
            return JsonResponse({"members": [member_json(m) for m in rows], "can_change": is_owner(request.user, org)})
        if not (settings.DEBUG and getattr(settings, "ALLOW_LOCAL_ACCOUNT_CREATION", False)):
            return JsonResponse({"error": "Použijte pozvánku pro nový účet."}, status=403)
        data = body(request)
        password = data.get("password")
        if not isinstance(password, str) or not password or len(password) > 256:
            raise ValidationError("Neplatné heslo.")
        member = create_staff_account(request.user, org, string(data, "username", 150),
            password, string(data, "role", 16), permissions(data))
        return JsonResponse(member_json(member), status=201)
    except (PermissionDenied, ValidationError, IntegrityError) as exc:
        return fail(exc)

@never_cache
@csrf_protect
@require_http_methods(["POST"])
def member_change(request, organization_id, member_id):
    org, error = scoped(request, organization_id)
    if error is not None:
        return error
    try:
        if not is_owner(request.user, org):
            raise PermissionDenied()
        data = body(request)
        member = change_member(request.user, org, member_id, active=boolean(data, "active"),
            role=string(data, "role", 16), permissions=permissions(data), reason=string(data, "reason", 500))
        return JsonResponse(member_json(member))
    except (PermissionDenied, ValidationError, IntegrityError) as exc:
        return fail(exc)

@never_cache
@csrf_protect
@require_http_methods(["POST"])
def plants(request, organization_id):
    org, error = scoped(request, organization_id)
    if error is not None:
        return error
    try:
        require(request.user, org, "plants.manage")
        plant = create_plant(request.user, org, string(body(request), "name", 200))
        return JsonResponse({"id": str(plant.pk), "name": plant.name}, status=201)
    except (PermissionDenied, ValidationError, IntegrityError) as exc:
        return fail(exc)

@never_cache
@csrf_protect
@require_http_methods(["GET", "POST"])
def modules(request, organization_id):
    org, error = scoped(request, organization_id)
    if error is not None:
        return error
    try:
        require(request.user, org, "modules.manage")
        if request.method == "POST":
            data = body(request)
            set_module(request.user, org, string(data, "key", 64),
                boolean(data, "enabled"), string(data, "reason", 500))
        states = dict(ModuleState.objects.filter(organization=org).values_list("key", "enabled"))
        return JsonResponse({"modules": [{"key": k, "enabled": states.get(k, False),
            "requires": sorted(MODULE_DEPENDENCIES.get(k, set()))} for k in sorted(OPTIONAL_MODULES)]})
    except (PermissionDenied, ValidationError, IntegrityError) as exc:
        return fail(exc)

@never_cache
@require_GET
def audit(request, organization_id):
    org, error = scoped(request, organization_id)
    if error is not None:
        return error
    try:
        require(request.user, org, "audit.view")
        rows = AuditEvent.objects.filter(organization=org).select_related("actor")
        if request.GET.get("action"):
            rows = rows.filter(action=request.GET["action"][:80])
        if request.GET.get("actor"):
            rows = rows.filter(actor__username__icontains=request.GET["actor"][:150])
        try:
            page = int(request.GET.get("page", "1"))
            if not 1 <= page <= 10000:
                raise ValueError()
        except ValueError:
            raise ValidationError("Neplatná stránka.")
        events = list(rows[(page-1)*50:page*50+1])
        return JsonResponse({"events": [{"id": a.pk, "actor": a.actor.username, "action": a.action,
            "object_type": a.object_type, "object_id": a.object_id, "before": a.before, "after": a.after,
            "reason": a.reason, "created_at": a.created_at.isoformat()} for a in events[:50]],
            "page": page, "has_next": len(events) > 50})
    except (PermissionDenied, ValidationError) as exc:
        return fail(exc)

@never_cache
@csrf_protect
@require_http_methods(["POST"])
def member_scope(request, organization_id, member_id):
    org, error = scoped(request, organization_id)
    if error is not None:
        return error
    try:
        data = body(request)
        member = set_plant_scope(request.user, org, member_id, boolean(data, "all_plants"),
            data.get("plant_ids", []), string(data, "reason", 500))
        return JsonResponse(member_json(member))
    except (PermissionDenied, ValidationError, IntegrityError) as exc:
        return fail(exc)
