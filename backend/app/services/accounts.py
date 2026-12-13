"""Customer account provisioning for guest checkout and price requests."""

from __future__ import annotations

import secrets
from datetime import timedelta

from fastapi import Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import Session as AuthSession
from app.models import User
from app.security import hash_password, hash_token, new_token, set_session_cookies
from app.services.seed import normalize_email
from app.utils import utcnow

PASSWORD_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz23456789"


def generate_password(length: int = 10) -> str:
    return "".join(secrets.choice(PASSWORD_ALPHABET) for _ in range(length))


def open_session(db: Session, user: User, response: Response) -> dict:
    settings = get_settings()
    raw = new_token()
    csrf = new_token()
    db.add(
        AuthSession(
            user_id=user.id,
            token_hash=hash_token(raw),
            expires_at=utcnow() + timedelta(hours=settings.session_ttl_hours),
        )
    )
    set_session_cookies(response, raw, csrf)
    return {"csrf_token": csrf}


def ensure_customer_account(
    db: Session,
    email: str,
    *,
    contact_name: str | None = None,
    company: str | None = None,
    phone: str | None = None,
) -> tuple[User, str | None]:
    """Return (user, plain_password_if_created).

    Creates a verified customer when the email is new. Existing admin emails are
    left untouched and returned without a password. Existing customers are
    returned without regenerating credentials.
    """
    normalized = normalize_email(email)
    existing = db.scalar(select(User).where(User.email_normalized == normalized))
    if existing is not None:
        if existing.role == "customer" and existing.is_active:
            changed = False
            if contact_name and not existing.contact_name:
                existing.contact_name = contact_name
                changed = True
            if company and not existing.company:
                existing.company = company
                changed = True
            if phone and not existing.phone:
                existing.phone = phone
                changed = True
            if changed:
                existing.updated_at = utcnow()
        return existing, None

    password = generate_password()
    user = User(
        email_normalized=normalized,
        password_hash=hash_password(password),
        role="customer",
        is_active=True,
        contact_name=contact_name,
        company=company,
        phone=phone,
        email_verified_at=utcnow(),
    )
    db.add(user)
    db.flush()
    return user, password
