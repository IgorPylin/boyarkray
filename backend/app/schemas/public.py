"""Public request bodies. Responses are built explicitly so prices can be omitted."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.schemas.common import strip_or_none, validate_phone


class PriceRequestIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr
    name: str | None = Field(default=None, max_length=200)
    company: str | None = Field(default=None, max_length=300)
    phone: str | None = Field(default=None, max_length=32)
    consent: bool

    @field_validator("name", "company", "phone", mode="before")
    @classmethod
    def blanks(cls, value):
        return strip_or_none(value)

    @field_validator("phone")
    @classmethod
    def normalize_phone(cls, value):
        if value is None:
            return None
        return validate_phone(value)

    @field_validator("consent")
    @classmethod
    def consent_required(cls, value: bool) -> bool:
        if value is not True:
            raise ValueError("Нужно согласие на обработку персональных данных")
        return value


class RegisterIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    contact_name: str | None = Field(default=None, max_length=200)
    company: str | None = Field(default=None, max_length=300)
    phone: str | None = Field(default=None, max_length=32)

    @field_validator("contact_name", "company", "phone", mode="before")
    @classmethod
    def blanks(cls, value):
        return strip_or_none(value)

    @field_validator("phone")
    @classmethod
    def normalize_phone(cls, value):
        if value is None:
            return None
        return validate_phone(value)


class LoginIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class ForgotPasswordIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr


class ResetPasswordIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    token: str = Field(min_length=20, max_length=256)
    password: str = Field(min_length=8, max_length=128)


class VerifyEmailIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    token: str = Field(min_length=20, max_length=256)


class AcceptInviteIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    token: str = Field(min_length=20, max_length=256)
    password: str = Field(min_length=8, max_length=128)
