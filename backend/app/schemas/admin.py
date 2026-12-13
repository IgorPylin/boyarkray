"""Admin write models. Purchase prices exist only here."""

from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.catalog_data import ALLOWED_UNITS
from app.schemas.common import SLUG_RE, strip_or_none, validate_inn, validate_phone
from app.schemas.customer import OrderCreate, OrderItemIn
from app.utils import moscow_today


class AdminCustomerCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr
    contact_name: str | None = Field(default=None, max_length=200)
    company: str | None = Field(default=None, max_length=300)
    phone: str | None = Field(default=None, max_length=32)
    inn: str | None = Field(default=None, max_length=12)
    default_address: str | None = Field(default=None, max_length=2000)

    @field_validator("contact_name", "company", "phone", "inn", "default_address", mode="before")
    @classmethod
    def blanks(cls, value):
        return strip_or_none(value)

    @field_validator("phone")
    @classmethod
    def normalize_phone(cls, value):
        if value is None:
            return None
        return validate_phone(value)

    @field_validator("inn")
    @classmethod
    def inn(cls, value):
        return validate_inn(value)


class AdminCustomerPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    contact_name: str | None = Field(default=None, max_length=200)
    company: str | None = Field(default=None, max_length=300)
    phone: str | None = Field(default=None, max_length=32)
    inn: str | None = Field(default=None, max_length=12)
    default_address: str | None = Field(default=None, max_length=2000)
    is_active: bool | None = None
    email_verified: bool | None = None

    @field_validator("contact_name", "company", "phone", "inn", "default_address", mode="before")
    @classmethod
    def blanks(cls, value):
        return strip_or_none(value)

    @field_validator("phone")
    @classmethod
    def normalize_phone(cls, value):
        if value is None:
            return None
        return validate_phone(value)

    @field_validator("inn")
    @classmethod
    def inn(cls, value):
        return validate_inn(value)


class AdminOrderCreate(OrderCreate):
    customer_id: int = Field(ge=1)


class AdminOrderPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    version: int = Field(ge=1)
    admin_note: str | None = Field(default=None, max_length=4000)
    address: str | None = Field(default=None, max_length=2000)
    requested_delivery_date: date | None = None
    requested_window: str | None = Field(default=None, max_length=80)
    contact_name: str | None = Field(default=None, max_length=200)
    phone: str | None = Field(default=None, max_length=32)
    company: str | None = Field(default=None, max_length=300)
    customer_comment: str | None = Field(default=None, max_length=2000)
    needs_review: bool | None = None
    items: list[OrderItemIn] | None = Field(default=None, max_length=100)

    @field_validator(
        "admin_note",
        "address",
        "requested_window",
        "contact_name",
        "phone",
        "company",
        "customer_comment",
        mode="before",
    )
    @classmethod
    def blanks(cls, value):
        return strip_or_none(value)

    @field_validator("phone")
    @classmethod
    def normalize_phone(cls, value):
        if value is None:
            return None
        return validate_phone(value)

    @field_validator("requested_delivery_date")
    @classmethod
    def not_past(cls, value: date | None) -> date | None:
        if value is not None and value < moscow_today():
            raise ValueError("Дата доставки не может быть в прошлом")
        return value


class StatusChange(BaseModel):
    model_config = ConfigDict(extra="forbid")

    version: int = Field(ge=1)
    status: Literal[
        "quote_sent",
        "delivery_scheduled",
        "delivering",
        "delivered",
        "rejected",
    ]
    comment: str | None = Field(default=None, max_length=2000)
    scheduled_delivery_date: date | None = None
    scheduled_window: str | None = Field(default=None, max_length=80)

    @field_validator("comment", "scheduled_window", mode="before")
    @classmethod
    def blanks(cls, value):
        return strip_or_none(value)


class QuoteItemIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    product_id: int = Field(ge=1)
    sale_price_minor: int = Field(ge=0, le=10**12)


class QuoteCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    version: int = Field(ge=1)
    items: list[QuoteItemIn] = Field(min_length=1, max_length=100)
    delivery_minor: int = Field(ge=0, le=10**12)
    valid_until: date
    terms: str | None = Field(default=None, max_length=4000)

    @field_validator("terms", mode="before")
    @classmethod
    def blanks(cls, value):
        return strip_or_none(value)

    @field_validator("valid_until")
    @classmethod
    def not_past(cls, value: date) -> date:
        if value < moscow_today():
            raise ValueError("Срок действия КП не может быть в прошлом")
        return value


class QuoteSend(BaseModel):
    model_config = ConfigDict(extra="forbid")

    version: int = Field(ge=1)


class QuoteAccept(BaseModel):
    model_config = ConfigDict(extra="forbid")

    version: int = Field(ge=1)
    channel: Literal["phone", "email", "other"]


class CategoryIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=200)
    slug: str = Field(min_length=2, max_length=80)
    sort_order: int = Field(default=0, ge=0, le=100000)
    is_active: bool = True

    @field_validator("name", "slug", mode="before")
    @classmethod
    def strip_text(cls, value):
        if not isinstance(value, str):
            return value
        return value.strip()

    @field_validator("slug")
    @classmethod
    def slug_ok(cls, value: str) -> str:
        if not SLUG_RE.fullmatch(value):
            raise ValueError("Slug: латиница, цифры и дефис")
        return value


class CategoryPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=1, max_length=200)
    slug: str | None = Field(default=None, min_length=2, max_length=80)
    sort_order: int | None = Field(default=None, ge=0, le=100000)
    is_active: bool | None = None

    @field_validator("name", "slug", mode="before")
    @classmethod
    def strip_text(cls, value):
        return strip_or_none(value)

    @field_validator("slug")
    @classmethod
    def slug_ok(cls, value: str | None) -> str | None:
        if value is None:
            return None
        if not SLUG_RE.fullmatch(value):
            raise ValueError("Slug: латиница, цифры и дефис")
        return value


class ProductIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    category_id: int = Field(ge=1)
    sku: str = Field(min_length=2, max_length=32)
    name: str = Field(min_length=1, max_length=300)
    source_name: str | None = Field(default=None, max_length=300)
    description: str | None = Field(default=None, max_length=4000)
    unit: str | None = None
    min_qty_milli: int | None = Field(default=None, gt=0, le=1_000_000_000)
    step_qty_milli: int | None = Field(default=None, gt=0, le=1_000_000_000)
    purchase_price_minor: int | None = Field(default=None, ge=0, le=10**12)
    sale_price_minor: int | None = Field(default=None, ge=0, le=10**12)
    is_active: bool = True
    sort_order: int = Field(default=0, ge=0, le=1_000_000)

    @field_validator("sku", "name", mode="before")
    @classmethod
    def strip_required(cls, value):
        if not isinstance(value, str) or not value.strip():
            raise ValueError("Поле не может быть пустым")
        return value.strip()

    @field_validator("source_name", "description", "unit", mode="before")
    @classmethod
    def blanks(cls, value):
        return strip_or_none(value)

    @field_validator("unit")
    @classmethod
    def unit_ok(cls, value):
        if value is None:
            return None
        if value not in ALLOWED_UNITS:
            raise ValueError("Единица: кг, шт, упаковка, ящик, ведро или пучок")
        return value


class ProductPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    category_id: int | None = Field(default=None, ge=1)
    sku: str | None = Field(default=None, min_length=2, max_length=32)
    name: str | None = Field(default=None, min_length=1, max_length=300)
    source_name: str | None = Field(default=None, max_length=300)
    description: str | None = Field(default=None, max_length=4000)
    image_alt: str | None = Field(default=None, max_length=300)
    image_status: str | None = Field(default=None, max_length=40)
    unit: str | None = None
    min_qty_milli: int | None = Field(default=None, gt=0, le=1_000_000_000)
    step_qty_milli: int | None = Field(default=None, gt=0, le=1_000_000_000)
    purchase_price_minor: int | None = Field(default=None, ge=0, le=10**12)
    sale_price_minor: int | None = Field(default=None, ge=0, le=10**12)
    is_active: bool | None = None
    sort_order: int | None = Field(default=None, ge=0, le=1_000_000)

    @field_validator("sku", "name", "source_name", "description", "unit", "image_alt", mode="before")
    @classmethod
    def blanks(cls, value):
        return strip_or_none(value)

    @field_validator("image_status")
    @classmethod
    def image_status_ok(cls, value: str | None) -> str | None:
        if value is None:
            return None
        allowed = {"illustrative", "placeholder", "requires_supplier_review"}
        if value not in allowed:
            raise ValueError("Статус изображения: illustrative, placeholder или requires_supplier_review")
        return value

    @field_validator("unit")
    @classmethod
    def unit_ok(cls, value):
        if value is None:
            return None
        if value not in ALLOWED_UNITS:
            raise ValueError("Единица: кг, шт, упаковка, ящик, ведро или пучок")
        return value


class PriceRequestPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    state: Literal["sent"] | None = None
    admin_note: str | None = Field(default=None, max_length=4000)

    @field_validator("admin_note", mode="before")
    @classmethod
    def blanks(cls, value):
        return strip_or_none(value)


class SettingsPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    public_prices_enabled: bool | None = None
    recurring_lead_days: int | None = Field(default=None, ge=0, le=14)
    contact_email: str | None = Field(default=None, max_length=320)
    contact_phone: str | None = Field(default=None, max_length=32)
    contact_note: str | None = Field(default=None, max_length=2000)

    @field_validator("contact_email", "contact_phone", "contact_note", mode="before")
    @classmethod
    def blanks(cls, value):
        return strip_or_none(value)


class RecurringAdminPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    state: Literal["active", "paused", "stopped"] | None = None
    address: str | None = Field(default=None, max_length=2000)
    weekdays: list[int] | None = None
    end_date: date | None = None
    clear_end_date: bool = False
    items: list[OrderItemIn] | None = Field(default=None, max_length=100)

    @field_validator("address", mode="before")
    @classmethod
    def blanks(cls, value):
        return strip_or_none(value)

    @field_validator("weekdays")
    @classmethod
    def weekdays_iso(cls, value: list[int] | None) -> list[int] | None:
        if value is None:
            return None
        if not value or any(day < 1 or day > 7 for day in value):
            raise ValueError("Дни недели указываются числами от 1 (пн) до 7 (вс)")
        return sorted(set(value))
