"""TOTP enrollment and verification. Call mutation helpers with a locked User row."""
import hashlib
import hmac
import secrets
import time

import pyotp
from cryptography.fernet import Fernet, InvalidToken
from django.conf import settings
from django.core.exceptions import ValidationError

from .models import MFADevice

def cipher():
    key = getattr(settings, "MFA_ENCRYPTION_KEY", "")
    try:
        return Fernet(key.encode())
    except (ValueError, TypeError) as exc:
        raise ValidationError("Dvoufázové ověření není správně nakonfigurováno.") from exc

def available():
    try:
        cipher()
        return True
    except ValidationError:
        return False

def encrypt(secret):
    return cipher().encrypt(secret.encode()).decode()

def decrypt(value):
    try:
        return cipher().decrypt(value.encode()).decode()
    except (InvalidToken, ValueError, UnicodeError) as exc:
        raise ValidationError("Ověření není dostupné. Kontaktujte správce.") from exc

def current_step(secret, code, last_step=-1):
    if not isinstance(code, str) or len(code) != 6 or not code.isascii() or not code.isdigit():
        return None
    otp = pyotp.TOTP(secret)
    step = int(time.time()) // otp.interval
    for candidate in (step, step-1, step+1):
        if candidate > last_step and hmac.compare_digest(otp.at(candidate*otp.interval), code):
            return candidate
    return None

def recovery_digest(code):
    return hashlib.sha256(code.strip().encode()).hexdigest()

def verify_locked(user, code):
    device = MFADevice.objects.select_for_update().filter(user=user).first()
    if device is None:
        return True
    if not isinstance(code, str) or len(code)>128:
        return False
    # Recovery codes can be used even if the TOTP key is temporarily unavailable.
    digest = recovery_digest(code)
    for saved in device.recovery_digests:
        if hmac.compare_digest(saved, digest):
            device.recovery_digests = [d for d in device.recovery_digests if d != saved]
            device.save(update_fields=["recovery_digests"])
            return True
    step = current_step(decrypt(device.secret_encrypted), code, device.last_step)
    if step is None:
        return False
    device.last_step = step
    device.save(update_fields=["last_step"])
    return True

def new_recovery_codes():
    codes = [secrets.token_urlsafe(18) for _ in range(10)]
    return codes, [recovery_digest(code) for code in codes]
