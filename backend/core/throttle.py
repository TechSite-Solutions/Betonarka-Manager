"""Database-backed, fixed-window authentication throttling.
Do not trust client-supplied forwarding headers. Behind a reverse proxy, configure
edge rate limiting and a trusted client-IP strategy before production.
"""
import hashlib
import hmac
from datetime import timedelta
from django.conf import settings
from django.db import transaction
from django.http import JsonResponse
from django.utils import timezone
from .models import AuthThrottle

WINDOW = timedelta(minutes=10)

def key_for(*parts):
    return hmac.new(settings.SECRET_KEY.encode(), "\x00".join(parts).encode(), hashlib.sha256).hexdigest()

@transaction.atomic
def allow(request, purpose, username=None):
    ip = request.META.get("REMOTE_ADDR", "unknown")
    buckets = [(key_for(purpose, "ip", ip), 30)]
    if username is not None:
        buckets.append((key_for(purpose, "ip-user", ip, username.casefold()), 5))
    now = timezone.now()
    rows = []
    for key, limit in sorted(buckets):
        row, _ = AuthThrottle.objects.select_for_update().get_or_create(key=key, defaults={"window_start": now})
        if row.window_start + WINDOW <= now:
            row.window_start, row.attempts = now, 0
        rows.append((row, limit))
    if any(row.attempts >= limit for row, limit in rows):
        return False
    for row, _ in rows:
        row.attempts += 1
        row.save(update_fields=["window_start", "attempts"])
    return True

def blocked():
    response = JsonResponse({"error":"Příliš mnoho pokusů. Zkuste to později."}, status=429)
    response["Retry-After"] = str(int(WINDOW.total_seconds()))
    return response
