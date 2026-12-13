"""Database session and auth dependencies."""

from __future__ import annotations

from typing import Annotated

from fastapi import Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import SessionLocal
from app.models import Session as AuthSession
from app.models import User
from app.security import hash_token
from app.utils import utcnow


def get_db():
    db = SessionLocal()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


Db = Annotated[Session, Depends(get_db)]


def get_current_user(request: Request, db: Db) -> User:
    raw = request.cookies.get(get_settings().cookie_name)
    if not raw:
        raise HTTPException(status_code=401, detail="Требуется авторизация")
    auth_session = db.scalar(select(AuthSession).where(AuthSession.token_hash == hash_token(raw)))
    now = utcnow()
    if auth_session is None or auth_session.revoked_at is not None or auth_session.expires_at <= now:
        raise HTTPException(status_code=401, detail="Сессия недействительна")
    user = db.get(User, auth_session.user_id)
    if user is None or not user.is_active:
        raise HTTPException(status_code=403, detail="Учётная запись отключена")
    return user


def get_optional_user(request: Request, db: Db) -> User | None:
    if not request.cookies.get(get_settings().cookie_name):
        return None
    try:
        return get_current_user(request, db)
    except HTTPException:
        return None


CurrentUser = Annotated[User, Depends(get_current_user)]
OptionalUser = Annotated[User | None, Depends(get_optional_user)]


def require_admin(user: CurrentUser) -> User:
    if user.role != "admin":
        raise HTTPException(status_code=403, detail="Недостаточно прав")
    return user


def require_verified_customer(user: CurrentUser) -> User:
    if user.role != "customer":
        raise HTTPException(status_code=403, detail="Доступно только клиентам")
    if user.email_verified_at is None:
        raise HTTPException(status_code=403, detail="Подтвердите адрес электронной почты")
    return user


AdminUser = Annotated[User, Depends(require_admin)]
VerifiedCustomer = Annotated[User, Depends(require_verified_customer)]


def require_idempotency_key(request: Request) -> str:
    key = request.headers.get("idempotency-key", "").strip()
    if not key:
        raise HTTPException(status_code=400, detail="Укажите заголовок Idempotency-Key")
    if len(key) < 8 or len(key) > 200:
        raise HTTPException(status_code=400, detail="Некорректный Idempotency-Key")
    return key


IdempotencyKeyHeader = Annotated[str, Depends(require_idempotency_key)]
