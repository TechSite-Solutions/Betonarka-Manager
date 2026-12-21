"""Local development invitation API; tokens are passed in POST bodies, never URLs."""
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError
from django.http import JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_http_methods, require_POST
from .admin_views import scoped, body, string, permissions, fail
from .models import Invitation
from .services import require, is_owner
from . import invitations, throttle

def summary(i):
    return {"id": str(i.pk), "username": i.username, "role": i.role,
        "permissions": i.permissions, "all_plants":i.all_plants, "plant_ids":i.plant_ids, "expires_at": i.expires_at.isoformat(),
        "consumed": i.consumed_at is not None, "revoked": i.revoked_at is not None}

@never_cache
@csrf_protect
@require_http_methods(["GET", "POST"])
def manage(request, organization_id):
    org, error = scoped(request, organization_id)
    if error is not None:
        return error
    try:
        require(request.user, org, "members.manage")
        if request.method == "GET":
            rows = Invitation.objects.filter(organization=org)
            if not is_owner(request.user, org):
                rows = rows.filter(created_by=request.user)
            return JsonResponse({"invitations": [summary(i) for i in rows[:200]]})
        data = body(request)
        invitation, token = invitations.issue(request.user, org, string(data, "username", 150),
            string(data, "role", 16), permissions(data), all_plants=data.get("all_plants"), plant_ids=data.get("plant_ids", []))
        return JsonResponse({"invitation": summary(invitation), "token": token}, status=201)
    except (PermissionDenied, ValidationError, IntegrityError) as exc:
        return fail(exc)

@never_cache
@csrf_protect
@require_POST
def revoke(request, organization_id, invitation_id):
    org, error = scoped(request, organization_id)
    if error is not None:
        return error
    try:
        invitation = invitations.revoke(request.user, org, invitation_id)
        return JsonResponse(summary(invitation))
    except (PermissionDenied, ValidationError, IntegrityError) as exc:
        return fail(exc)

@never_cache
@csrf_protect
@require_POST
def accept(request):
    if request.user.is_authenticated:
        return JsonResponse({"error": "Nejprve se odhlaste."}, status=409)
    if not throttle.allow(request, "invitation"):
        return throttle.blocked()
    try:
        data = body(request)
        token = string(data, "token", 128)
        password = data.get("password")
        if not isinstance(password, str) or not password or len(password) > 256:
            raise ValidationError("Neplatné heslo.")
        invitations.accept(token, password)
        return JsonResponse({"accepted": True}, status=201)
    except (PermissionDenied, ValidationError, IntegrityError) as exc:
        return fail(exc)
