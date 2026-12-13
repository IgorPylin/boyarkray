"""Email notifications.

SMTP is used when SMTP_HOST is set. Otherwise the call is a stub: it logs the
recipient and subject (never the body, which may contain a token) and records
success. Callers must not roll back a saved order if this returns False.
"""

from __future__ import annotations

import logging
import smtplib
from email.message import EmailMessage

from app.config import get_settings

logger = logging.getLogger("boyarskiy.email")


def send_email(to: str, subject: str, body: str) -> bool:
    settings = get_settings()
    logger.info("email notification to=%s subject=%s", to, subject)
    if not settings.smtp_configured:
        logger.info("email stub recorded success (SMTP not configured) to=%s", to)
        return True
    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = settings.smtp_from or settings.smtp_user or "noreply@localhost"
    message["To"] = to
    message.set_content(body)
    try:
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=10) as smtp:
            if settings.smtp_tls:
                smtp.starttls()
            if settings.smtp_user:
                smtp.login(settings.smtp_user, settings.smtp_password or "")
            smtp.send_message(message)
    except Exception:
        logger.exception("email smtp failed to=%s subject=%s", to, subject)
        return False
    logger.info("email smtp success to=%s", to)
    return True


def _safe(to: str | None, subject: str, body: str) -> bool:
    if not to:
        logger.info("email skipped, no recipient subject=%s", subject)
        return True
    try:
        return send_email(to, subject, body)
    except Exception:
        logger.exception("email failed subject=%s", subject)
        return False


def notify_verify(email: str, token: str) -> bool:
    settings = get_settings()
    body = (
        "Подтвердите адрес электронной почты в сервисе «Боярский Край Фреш».\n\n"
        f"Токен: {token}\n"
        f"Отправьте его методом POST на {settings.public_base_url}/api/v1/auth/verify\n"
    )
    return _safe(email, "Подтверждение email", body)


def notify_reset(email: str, token: str) -> bool:
    settings = get_settings()
    reset_url = f"{settings.public_base_url.rstrip('/')}/account/?reset_token={token}"
    body = (
        "Запрос на смену пароля в сервисе «Боярский Край Фреш».\n\n"
        f"Откройте ссылку, чтобы задать новый пароль:\n{reset_url}\n\n"
        "Ссылка действует ограниченное время. Если вы не запрашивали смену пароля, проигнорируйте это письмо.\n"
    )
    return _safe(email, "Восстановление пароля", body)


def notify_invite(email: str, token: str) -> bool:
    settings = get_settings()
    body = (
        "Вас пригласили в сервис «Боярский Край Фреш».\n\n"
        f"Токен: {token}\n"
        f"Задайте пароль методом POST на {settings.public_base_url}/api/v1/auth/accept-invite\n"
    )
    return _safe(email, "Приглашение в личный кабинет", body)


def notify_admin_new_order(number: str, company: str, delivery_date: str, needs_review: bool) -> bool:
    admin = get_settings().admin_email
    extra = " Требуется проверка состава." if needs_review else ""
    body = f"Новая заявка {number}. Компания: {company}. Дата: {delivery_date}.{extra}"
    return _safe(admin, f"Новая заявка {number}", body)


def notify_admin_price_request(
    email: str,
    company: str | None,
    *,
    name: str | None = None,
    phone: str | None = None,
) -> bool:
    admin = get_settings().admin_email
    body = (
        f"Запрос прайса от {email}.\n"
        f"Имя: {name or '—'}\n"
        f"Компания: {company or '—'}\n"
        f"Телефон: {phone or '—'}"
    )
    return _safe(admin, "Новый запрос прайса", body)


def notify_customer_status(email: str, number: str, status: str) -> bool:
    body = f"Статус заявки {number} изменён: {status}."
    return _safe(email, f"Заявка {number}: {status}", body)


def notify_customer_quote(email: str, number: str, total_minor: int) -> bool:
    rub = total_minor / 100
    body = (
        f"По заявке {number} подготовлено коммерческое предложение. "
        f"Итого: {rub:.2f} RUB. Откройте личный кабинет, чтобы посмотреть состав."
    )
    return _safe(email, f"Коммерческое предложение по заявке {number}", body)
