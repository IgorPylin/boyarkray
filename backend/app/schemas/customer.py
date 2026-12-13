"""Customer cabinet and order payloads. Clients never send prices."""

from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator

from app.schemas.common import strip_or_none, validate_inn, validate_phone
from app.utils import moscow_today


class OrderItemIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    product_id: int = Field(ge=1)
    quantity_milli: int = Field(gt=0, le=1_000_000_000)


class EstimateIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    items: list[OrderItemIn] = Field(min_length=1, max_length=100)


class RecurrenceIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["weekly"]
    weekdays: list[int] = Field(min_length=1, max_length=7)
    end_date: date | None = None

    @field_validator("weekdays")
    @classmethod
    def weekdays_iso(cls, value: list[int]) -> list[int]:
        if any(day < 1 or day > 7 for day in value):
            raise ValueError("Дни недели указываются числами от 1 (пн) до 7 (вс)")
        return sorted(set(value))


class OrderCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    items: list[OrderItemIn] = Field(min_length=1, max_length=100)
    company: str = Field(min_length=1, max_length=300)
    contact_name: str = Field(min_length=1, max_length=200)
    phone: str = Field(min_length=1, max_length=32)
    email: EmailStr | None = None
    address: str = Field(min_length=1, max_length=2000)
    requested_delivery_date: date
    requested_window: str | None = Field(default=None, max_length=80)
    comment: str | None = Field(default=None, max_length=2000)
    recurrence: RecurrenceIn | None = None

    @field_validator("company", "contact_name", "phone", "address", mode="before")
    @classmethod
    def required_strip(cls, value):
        if not isinstance(value, str) or not value.strip():
            raise ValueError("Поле не может быть пустым")
        return value.strip()

    @field_validator("requested_window", "comment", mode="before")
    @classmethod
    def optional_strip(cls, value):
        return strip_or_none(value)

    @field_validator("phone")
    @classmethod
    def check_phone(cls, value: str) -> str:
        return validate_phone(value)

    @field_validator("requested_delivery_date")
    @classmethod
    def not_in_the_past(cls, value: date) -> date:
        if value < moscow_today():
            raise ValueError("Дата доставки не может быть в прошлом")
        return value

    @model_validator(mode="after")
    def recurrence_end(self):
        if (
            self.recurrence
            and self.recurrence.end_date
            and self.recurrence.end_date < self.requested_delivery_date
        ):
            raise ValueError("Дата окончания расписания раньше первой поставки")
        return self


class ProfilePatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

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
    def normalize_inn(cls, value):
        return validate_inn(value)


class RecurringStatePatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    state: Literal["active", "paused", "stopped"]
