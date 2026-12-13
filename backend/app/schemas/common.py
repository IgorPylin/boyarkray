"""Shared validators."""

from __future__ import annotations

import re

PHONE_RE = re.compile(r"^[0-9+\-()\s]{10,32}$")
SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


def validate_phone(value: str) -> str:
    value = value.strip()
    digits = re.sub(r"\D", "", value)
    if not PHONE_RE.fullmatch(value) or not 10 <= len(digits) <= 15:
        raise ValueError("Укажите телефон: от 10 до 15 цифр")
    return value


def validate_inn(value: str | None) -> str | None:
    if value is None:
        return None
    value = value.strip()
    if value == "":
        return None
    if not re.fullmatch(r"\d{10}|\d{12}", value):
        raise ValueError("ИНН должен содержать 10 или 12 цифр")
    return value


def strip_or_none(value):
    if isinstance(value, str):
        value = value.strip()
        return value or None
    return value
