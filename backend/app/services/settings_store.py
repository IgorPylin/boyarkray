"""Key/value settings. Public readers must use an explicit whitelist."""

from __future__ import annotations

import json

from sqlalchemy.orm import Session

from app.models import Setting
from app.utils import utcnow

PUBLIC_KEYS = ("public_prices_enabled",)


def get_setting(db: Session, key: str, default=None):
    row = db.get(Setting, key)
    if row is None:
        return default
    return json.loads(row.value_json)


def set_setting(db: Session, key: str, value) -> None:
    payload = json.dumps(value, ensure_ascii=False)
    row = db.get(Setting, key)
    if row is None:
        db.add(Setting(key=key, value_json=payload, updated_at=utcnow()))
    else:
        row.value_json = payload
        row.updated_at = utcnow()


def public_prices_enabled(db: Session) -> bool:
    return bool(get_setting(db, "public_prices_enabled", False))


def recurring_lead_days(db: Session) -> int:
    raw = get_setting(db, "recurring_lead_days", 2)
    try:
        value = int(raw)
    except (TypeError, ValueError):
        return 2
    return max(0, min(value, 14))


def public_settings(db: Session) -> dict:
    return {"public_prices_enabled": public_prices_enabled(db)}


def admin_settings(db: Session) -> dict:
    return {
        "public_prices_enabled": public_prices_enabled(db),
        "recurring_lead_days": recurring_lead_days(db),
        "contact_email": get_setting(db, "contact_email", None),
        "contact_phone": get_setting(db, "contact_phone", None),
        "contact_note": get_setting(db, "contact_note", None),
    }
