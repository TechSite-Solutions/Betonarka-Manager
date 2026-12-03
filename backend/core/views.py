import json
from . import throttle, mfa
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import transaction
from django.contrib.auth import authenticate, login, logout
from django.http import JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect, ensure_csrf_cookie
from django.views.decorators.http import require_GET, require_POST
from .models import Membership, Organization, MFADevice, ModuleState
from .services import PERMISSIONS, has_permission, is_owner, membership_for, visible_plants

@never_cache
@require_GET
@ensure_csrf_cookie
def session(request):
    if not request.user.is_authenticated:
        return JsonResponse({"authenticated": False})
    memberships = Membership.objects.filter(user=request.user, active=True).select_related("organization").order_by("organization__name")
    return JsonResponse({"authenticated": True, "username": request.user.get_username(),
        "organizations": [{"id": str(m.organization_id), "name": m.organization.name,
            "role": m.role, "permissions": [p for p in sorted(PERMISSIONS) if has_permission(request.user, m.organization, p)]}
            for m in memberships]})

@never_cache
@require_POST
@csrf_protect
def sign_in(request):
    if request.user.is_authenticated:
        return JsonResponse({"error": "Již jste přihlášeni."}, status=409)
    try:
        if len(request.body) > 16000:
            raise ValueError()
        data = json.loads(request.body)
        username, password = data["username"], data["password"]
        if not isinstance(username, str) or not isinstance(password, str) or len(username)>150 or len(password)>256:
            raise ValueError()
    except (ValueError, KeyError, TypeError, UnicodeDecodeError):
        return JsonResponse({"error": "Neplatné přihlašovací údaje."}, status=400)
    if not throttle.allow(request, "login", username):
        return throttle.blocked()
    user = authenticate(request, username=username, password=password)
    if user is None:
        return JsonResponse({"error": "Neplatné přihlašovací údaje."}, status=401)
    try:
        with transaction.atomic():
            locked = get_user_model().objects.select_for_update().get(pk=user.pk)
            if not locked.is_active or locked.password != user.password:
                return JsonResponse({"error":"Neplatné přihlašovací údaje."}, status=401)
            if MFADevice.objects.filter(user=locked).exists():
                if not mfa.verify_locked(locked, data.get("code")):
                    return JsonResponse({"error":"Zadejte platný ověřovací nebo záložní kód.", "mfa_required":True}, status=401)
            login(request, locked, backend=user.backend)
    except ValidationError:
        return JsonResponse({"error":"Ověření není dostupné. Kontaktujte správce."}, status=503)
    return JsonResponse({"authenticated": True})

@require_POST
@csrf_protect
def sign_out(request):
    logout(request)
    return JsonResponse({"authenticated": False})

@never_cache
@require_GET
def organization_detail(request, organization_id):
    # Return 404 for unauthorized or nonexistent organization (no enumeration).
    if not request.user.is_authenticated:
        return JsonResponse({"error": "Přihlášení je vyžadováno."}, status=401)
    org = Organization.objects.filter(pk=organization_id).first()
    if org is None or membership_for(request.user, org) is None:
        return JsonResponse({"error": "Nenalezeno."}, status=404)
    return JsonResponse({"id": str(org.pk), "name": org.name,
        "plants": [{"id": str(p.pk), "name": p.name, "timezone":p.timezone} for p in visible_plants(request.user, org).order_by("name")],
        "enabled_modules": list(ModuleState.objects.filter(organization=org, enabled=True).order_by("key").values_list("key",flat=True)),
        "permissions": [p for p in sorted(PERMISSIONS) if has_permission(request.user, org, p)]})
