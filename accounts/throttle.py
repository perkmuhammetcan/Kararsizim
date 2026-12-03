"""Veritabanı tabanlı basit hız sınırlama.

Vercel'de her istek ayrı bir sunucusuz örnekte çalışabildiği için bellek içi sayaç işe yaramaz;
sayaçlar paylaşılan veritabanında tutulur.
"""

import hashlib
from datetime import timedelta

from django.conf import settings
from django.utils import timezone

from .models import AuthAttempt

Kind = AuthAttempt.Kind

LOGIN_WINDOW = timedelta(minutes=15)
LOGIN_MAX_PER_IDENTIFIER = 5
LOGIN_MAX_PER_IP = 20

SIGNUP_WINDOW = timedelta(hours=1)
SIGNUP_MAX_PER_IP = 5

RETENTION = timedelta(days=1)


def client_ip(request) -> str:
    """İstemci IP'si. Vercel, X-Forwarded-For başlığını kendisi yazar (istemcinin gönderdiğini ezer)."""
    if not settings.DEBUG:
        forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "")
        if forwarded:
            return forwarded.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR", "") or "unknown"


def _digest(value: str) -> str:
    return hashlib.sha256(f"{settings.SECRET_KEY}:{value}".encode()).hexdigest()


def _count(kind: str, raw_key: str, window: timedelta) -> int:
    since = timezone.now() - window
    return AuthAttempt.objects.filter(kind=kind, key=_digest(raw_key), created_at__gte=since).count()


def _record(kind: str, raw_key: str) -> None:
    AuthAttempt.objects.create(kind=kind, key=_digest(raw_key))
    AuthAttempt.objects.filter(created_at__lt=timezone.now() - RETENTION).delete()


def _normalize(identifier: str) -> str:
    return (identifier or "").strip().casefold()


# --- Giriş ------------------------------------------------------------------


def login_locked(request, identifier: str) -> bool:
    if request is None:
        return False
    if _count(Kind.LOGIN_FAIL_IP, client_ip(request), LOGIN_WINDOW) >= LOGIN_MAX_PER_IP:
        return True
    ident = _normalize(identifier)
    return bool(ident) and _count(Kind.LOGIN_FAIL_ID, ident, LOGIN_WINDOW) >= LOGIN_MAX_PER_IDENTIFIER


def record_login_failure(request, identifier: str) -> None:
    if request is None:
        return
    _record(Kind.LOGIN_FAIL_IP, client_ip(request))
    ident = _normalize(identifier)
    if ident:
        _record(Kind.LOGIN_FAIL_ID, ident)


def clear_login_failures(identifier: str) -> None:
    ident = _normalize(identifier)
    if ident:
        AuthAttempt.objects.filter(kind=Kind.LOGIN_FAIL_ID, key=_digest(ident)).delete()


# --- Kayıt ------------------------------------------------------------------


def signup_limited(request) -> bool:
    return _count(Kind.SIGNUP_IP, client_ip(request), SIGNUP_WINDOW) >= SIGNUP_MAX_PER_IP


def record_signup(request) -> None:
    _record(Kind.SIGNUP_IP, client_ip(request))
