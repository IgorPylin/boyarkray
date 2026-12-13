"""Registration, session cookies and password reset.

MVP: if SMTP_HOST is not configured, registration sets email_verified_at
immediately so orders can be placed without a mail server. A verify token is
still created. When SMTP_HOST is set, the account stays unverified until
POST /auth/verify. A failed send does not roll the registration back.
"""

from datetime import timedelta

from fastapi import APIRouter, HTTPException, Request, Response
from sqlalchemy import select

from app.config import get_settings
from app.deps import CurrentUser, Db
from app.models import Session as AuthSession
from app.models import User
from app.rate_limit import enforce_rate_limit
from app.schemas.public import AcceptInviteIn, ForgotPasswordIn, LoginIn, RegisterIn, ResetPasswordIn, VerifyEmailIn
from app.security import (
    clear_session_cookies,
    dummy_verify,
    hash_password,
    hash_token,
    new_token,
    set_session_cookies,
    verify_password,
)
from app.services.email import notify_reset, notify_verify
from app.services.seed import normalize_email
from app.services.users import consume_token, issue_token, revoke_all_sessions, serialize_user
from app.utils import utcnow

router = APIRouter(prefix="/auth", tags=["auth"])

NEUTRAL_RESET = (
    "Если учётная запись с таким email существует, мы отправили инструкции по восстановлению пароля"
)


def _open_session(db: Db, user: User, response: Response) -> dict:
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
    return {"user": serialize_user(user), "csrf_token": csrf}


@router.post("/register", status_code=201)
def register(body: RegisterIn, request: Request, db: Db):
    enforce_rate_limit(request, "register", limit=10, window_seconds=3600)
    email = normalize_email(str(body.email))
    if db.scalar(select(User.id).where(User.email_normalized == email)):
        raise HTTPException(status_code=409, detail="Пользователь с таким email уже зарегистрирован")
    user = User(
        email_normalized=email,
        password_hash=hash_password(body.password),
        role="customer",
        is_active=True,
        contact_name=body.contact_name,
        company=body.company,
        phone=body.phone,
    )
    # Auto-verify only when no SMTP server is configured. The verify token
    # is created either way; with SMTP the user must call /auth/verify.
    if not get_settings().smtp_configured:
        user.email_verified_at = utcnow()
    db.add(user)
    db.flush()
    token = issue_token(db, user, "verify", timedelta(hours=48))
    notify_verify(user.email_normalized, token)
    return serialize_user(user)


@router.post("/verify")
def verify_email(body: VerifyEmailIn, request: Request, db: Db):
    enforce_rate_limit(request, "verify", limit=20, window_seconds=3600)
    user = consume_token(db, body.token, "verify")
    user.email_verified_at = utcnow()
    user.updated_at = utcnow()
    return serialize_user(user)


@router.post("/login")
def login(body: LoginIn, request: Request, response: Response, db: Db):
    enforce_rate_limit(request, "login", limit=30, window_seconds=900)
    email = normalize_email(str(body.email))
    user = db.scalar(select(User).where(User.email_normalized == email))
    if user is None or not user.password_hash or not verify_password(body.password, user.password_hash):
        dummy_verify(body.password)
        raise HTTPException(status_code=401, detail="Неверный email или пароль")
    if not user.is_active:
        raise HTTPException(status_code=403, detail="Учётная запись отключена")
    return _open_session(db, user, response)


@router.post("/logout")
def logout(request: Request, response: Response, db: Db):
    raw = request.cookies.get(get_settings().cookie_name)
    if raw:
        auth_session = db.scalar(select(AuthSession).where(AuthSession.token_hash == hash_token(raw)))
        if auth_session is not None and auth_session.revoked_at is None:
            auth_session.revoked_at = utcnow()
    clear_session_cookies(response)
    return {"ok": True}


@router.get("/me")
def me(user: CurrentUser):
    return serialize_user(user)


@router.get("/csrf")
def csrf_token(request: Request, response: Response):
    settings = get_settings()
    token = request.cookies.get(settings.csrf_cookie_name)
    if not token:
        token = new_token()
        response.set_cookie(
            key=settings.csrf_cookie_name,
            value=token,
            httponly=False,
            secure=settings.cookie_secure,
            samesite="lax",
            path="/",
            max_age=settings.session_ttl_hours * 3600,
        )
    return {"csrf_token": token}


@router.post("/forgot-password")
def forgot_password(body: ForgotPasswordIn, request: Request, db: Db):
    enforce_rate_limit(request, "forgot", limit=5, window_seconds=3600)
    email = normalize_email(str(body.email))
    user = db.scalar(select(User).where(User.email_normalized == email))
    if user is not None and user.is_active:
        token = issue_token(db, user, "reset", timedelta(hours=1))
        notify_reset(user.email_normalized, token)
    return {"detail": NEUTRAL_RESET}


@router.post("/reset-password")
def reset_password(body: ResetPasswordIn, request: Request, db: Db):
    enforce_rate_limit(request, "reset", limit=10, window_seconds=3600)
    user = consume_token(db, body.token, "reset")
    user.password_hash = hash_password(body.password)
    if user.email_verified_at is None:
        user.email_verified_at = utcnow()
    user.updated_at = utcnow()
    revoke_all_sessions(db, user.id)
    return {"detail": "Пароль обновлён. Войдите с новым паролем."}


@router.post("/accept-invite")
def accept_invite(body: AcceptInviteIn, request: Request, db: Db):
    enforce_rate_limit(request, "invite", limit=10, window_seconds=3600)
    user = consume_token(db, body.token, "invite")
    user.password_hash = hash_password(body.password)
    user.email_verified_at = utcnow()
    user.updated_at = utcnow()
    return serialize_user(user)
