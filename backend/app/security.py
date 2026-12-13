"""Argon2id passwords, random tokens stored as SHA-256, session cookies."""

from __future__ import annotations

import hashlib
import hmac
import logging
import secrets

from argon2 import PasswordHasher
from argon2.exceptions import VerificationError, VerifyMismatchError
from fastapi import Response

from app.config import get_settings

logger = logging.getLogger("boyarskiy.security")

_hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,
    parallelism=4,
    hash_len=32,
    salt_len=16,
)
_dummy_hash: str | None = None


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return _hasher.verify(password_hash, password)
    except (VerifyMismatchError, VerificationError):
        return False


def dummy_verify(password: str) -> None:
    """Spend a hash check when the user does not exist, to narrow timing leaks."""
    global _dummy_hash
    if _dummy_hash is None:
        _dummy_hash = hash_password("not-a-real-password")
    verify_password(password, _dummy_hash)


def new_token() -> str:
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    settings = get_settings()
    digest = hashlib.sha256(f"{settings.secret_key}:{token}".encode("utf-8")).hexdigest()
    return digest


def tokens_equal(left: str, right: str) -> bool:
    try:
        return hmac.compare_digest(left, right)
    except ValueError:
        return False


def set_session_cookies(response: Response, raw_session: str, csrf_token: str) -> None:
    settings = get_settings()
    max_age = settings.session_ttl_hours * 3600
    common = {
        "max_age": max_age,
        "secure": settings.cookie_secure,
        "samesite": "lax",
        "path": "/",
    }
    response.set_cookie(key=settings.cookie_name, value=raw_session, httponly=True, **common)
    response.set_cookie(key=settings.csrf_cookie_name, value=csrf_token, httponly=False, **common)


def clear_session_cookies(response: Response) -> None:
    settings = get_settings()
    response.delete_cookie(settings.cookie_name, path="/", samesite="lax", secure=settings.cookie_secure)
    response.delete_cookie(settings.csrf_cookie_name, path="/", samesite="lax", secure=settings.cookie_secure)
