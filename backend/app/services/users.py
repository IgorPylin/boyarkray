"""User serializers and one-time auth tokens."""

from __future__ import annotations

from datetime import timedelta

from fastapi import HTTPException
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.models import AuthToken, Session as AuthSession
from app.models import User
from app.security import hash_token, new_token
from app.utils import isoformat_utc, utcnow


def serialize_user(user: User) -> dict:
    return {
        "id": user.id,
        "email": user.email_normalized,
        "role": user.role,
        "email_verified": user.email_verified_at is not None,
        "email_verified_at": isoformat_utc(user.email_verified_at),
        "is_active": user.is_active,
        "contact_name": user.contact_name,
        "company": user.company,
        "phone": user.phone,
        "inn": user.inn,
        "default_address": user.default_address,
        "created_at": isoformat_utc(user.created_at),
    }


def issue_token(db: Session, user: User, purpose: str, ttl: timedelta) -> str:
    raw = new_token()
    db.add(
        AuthToken(
            user_id=user.id,
            token_hash=hash_token(raw),
            purpose=purpose,
            expires_at=utcnow() + ttl,
        )
    )
    return raw


def consume_token(db: Session, raw: str, purpose: str) -> User:
    row = db.scalar(select(AuthToken).where(AuthToken.token_hash == hash_token(raw)))
    now = utcnow()
    if row is None or row.purpose != purpose or row.used_at is not None or row.expires_at <= now:
        raise HTTPException(status_code=400, detail="Ссылка недействительна или устарела")
    user = db.get(User, row.user_id)
    if user is None or not user.is_active:
        raise HTTPException(status_code=400, detail="Ссылка недействительна или устарела")
    row.used_at = now
    db.flush()
    db.execute(
        update(AuthToken)
        .where(
            AuthToken.user_id == user.id,
            AuthToken.purpose == purpose,
            AuthToken.used_at.is_(None),
        )
        .values(used_at=now)
    )
    return user


def revoke_all_sessions(db: Session, user_id: int) -> None:
    now = utcnow()
    db.execute(
        update(AuthSession)
        .where(AuthSession.user_id == user_id, AuthSession.revoked_at.is_(None))
        .values(revoked_at=now)
    )
