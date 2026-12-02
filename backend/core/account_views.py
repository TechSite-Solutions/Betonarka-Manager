"""Account security endpoints. No password, OTP or recovery secret in audit."""
import time
import pyotp
from django.contrib.auth import get_user_model, update_session_auth_hash
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import transaction
from django.http import JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_GET, require_POST
from .admin_views import body, fail
from .models import MFADevice, Membership
from .services import _audit
from . import mfa, throttle

PENDING = "mfa_pending"

def account_audit(user, action):
    for member in Membership.objects.filter(user=user, active=True).select_related("organization"):
        _audit(member.organization, user, action, user)

def password_field(data, key):
    value = data.get(key)
    if not isinstance(value, str) or not value or len(value)>256:
        raise ValidationError("Neplatné heslo.")
    return value

def locked_user(request):
    user = get_user_model().objects.select_for_update().get(pk=request.user.pk)
    if not user.is_active or user.get_session_auth_hash() != request.session.get("_auth_user_hash"):
        raise ValidationError("Přihlaste se znovu.")
    return user

def check_password(user, data):
    if not user.check_password(password_field(data, "current_password")):
        raise ValidationError("Neplatné současné heslo.")

def require_user(request):
    if not request.user.is_authenticated:
        return JsonResponse({"error":"Přihlášení je vyžadováno."}, status=401)
    if not throttle.allow(request, "account-security", str(request.user.pk)):
        return throttle.blocked()
    return None

@never_cache
@require_GET
def status(request):
    if not request.user.is_authenticated:
        return JsonResponse({"error":"Přihlášení je vyžadováno."}, status=401)
    device = MFADevice.objects.filter(user=request.user).first()
    return JsonResponse({"mfa_enabled":device is not None, "mfa_available":mfa.available(),
        "recovery_remaining":len(device.recovery_digests) if device else 0})

@never_cache
@csrf_protect
@require_POST
def change_password(request):
    error = require_user(request)
    if error is not None:
        return error
    try:
        data = body(request)
        new = password_field(data, "new_password")
        with transaction.atomic():
            user = locked_user(request)
            check_password(user, data)
            validate_password(new, user)
            if user.check_password(new):
                raise ValidationError("Zvolte jiné heslo.")
            if not mfa.verify_locked(user, data.get("code")):
                raise ValidationError("Neplatný ověřovací kód.")
            user.set_password(new)
            user.save(update_fields=["password"])
            account_audit(user, "account.password_changed")
        request.session.pop(PENDING, None)
        update_session_auth_hash(request, user)
        return JsonResponse({"changed":True})
    except ValidationError as exc:
        return fail(exc)

@never_cache
@csrf_protect
@require_POST
def begin(request):
    error = require_user(request)
    if error is not None:
        return error
    try:
        data = body(request)
        with transaction.atomic():
            user = locked_user(request)
            check_password(user, data)
            if MFADevice.objects.filter(user=user).exists():
                raise ValidationError("Dvoufázové ověření je již aktivní.")
            secret = pyotp.random_base32()
            pending = {"secret":mfa.encrypt(secret),"expires":int(time.time())+600}
        request.session[PENDING] = pending
        return JsonResponse({"secret":secret, "uri":pyotp.TOTP(secret).provisioning_uri(
            name=user.get_username(), issuer_name="Betonarka-Manager"), "expires_in":600})
    except ValidationError as exc:
        return fail(exc)

@never_cache
@csrf_protect
@require_POST
def confirm(request):
    error = require_user(request)
    if error is not None:
        return error
    try:
        data = body(request)
        pending = request.session.get(PENDING)
        if not pending or pending["expires"] <= time.time():
            raise ValidationError("Nastavení vypršelo. Začněte znovu.")
        with transaction.atomic():
            user = locked_user(request)
            check_password(user, data)
            if MFADevice.objects.filter(user=user).exists():
                raise ValidationError("Dvoufázové ověření je již aktivní.")
            step = mfa.current_step(mfa.decrypt(pending["secret"]),data.get("code"))
            if step is None:
                raise ValidationError("Neplatný ověřovací kód.")
            codes, digests = mfa.new_recovery_codes()
            MFADevice.objects.create(user=user,secret_encrypted=pending["secret"],
                last_step=step,recovery_digests=digests)
            # Rehash the verified password to invalidate previously issued sessions.
            user.set_password(password_field(data,"current_password"))
            user.save(update_fields=["password"])
            account_audit(user,"account.mfa_enabled")
        request.session.pop(PENDING,None)
        update_session_auth_hash(request,user)
        return JsonResponse({"enabled":True,"recovery_codes":codes})
    except ValidationError as exc:
        return fail(exc)

@never_cache
@csrf_protect
@require_POST
def disable(request):
    error = require_user(request)
    if error is not None:
        return error
    try:
        data = body(request)
        with transaction.atomic():
            user = locked_user(request)
            check_password(user,data)
            if not MFADevice.objects.filter(user=user).exists():
                raise ValidationError("Dvoufázové ověření není aktivní.")
            if not mfa.verify_locked(user,data.get("code")):
                raise ValidationError("Neplatný ověřovací kód.")
            MFADevice.objects.filter(user=user).delete()
            user.set_password(password_field(data,"current_password"))
            user.save(update_fields=["password"])
            account_audit(user,"account.mfa_disabled")
        request.session.pop(PENDING,None)
        update_session_auth_hash(request,user)
        return JsonResponse({"enabled":False})
    except ValidationError as exc:
        return fail(exc)
