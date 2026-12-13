"""Time, money and small helpers. Money is integer kopecks; qty is milli-units."""

from __future__ import annotations

import hashlib
import json
from datetime import date, datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from zoneinfo import ZoneInfo

MOSCOW = ZoneInfo("Europe/Moscow")


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def moscow_today() -> date:
    return datetime.now(MOSCOW).date()


def isoformat_utc(value: datetime | None) -> str | None:
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).isoformat()


def line_total_minor(price_minor: int, quantity_milli: int) -> int:
    """Round one line to kopecks, HALF_UP. NULL prices must not be passed in."""
    amount = (Decimal(price_minor) * Decimal(quantity_milli)) / Decimal(1000)
    return int(amount.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def canonical_hash(payload: dict) -> str:
    raw = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def like_pattern(query: str) -> str:
    escaped = query.casefold().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"
