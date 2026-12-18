"""Pydantic schemas for authentication, MFA, sessions, and password recovery."""

from datetime import datetime
from typing import Literal
import uuid

from pydantic import BaseModel, Field, field_validator


class RegisterAdvocateRequest(BaseModel):
    email: str = Field(min_length=5, max_length=255)
    phone_number: str | None = Field(default=None, min_length=8, max_length=20)
    password: str = Field(min_length=10, max_length=128)
    full_name: str = Field(min_length=2, max_length=200)
    full_name_hi: str | None = Field(default=None, max_length=200)
    jurisdiction_code: Literal["GBA", "BCUP"]
    bar_enrollment_number: str = Field(min_length=4, max_length=64, pattern=r"^[A-Za-z0-9/\-_]+$")
    cop_number: str | None = Field(default=None, max_length=64)
    enrollment_year: int = Field(ge=1950, le=2026)
    practice_city: str = Field(min_length=2, max_length=120)
    chamber_address_demo: str | None = Field(default=None, max_length=255)
    preferred_language: Literal["en", "hi"] = "en"
    acknowledge_fictional_demo: bool = True

    @field_validator("email")
    @classmethod
    def validate_email_format(cls, v: str) -> str:
        cleaned = v.strip().lower()
        if "@" not in cleaned or "." not in cleaned.split("@", 1)[-1]:
            raise ValueError("Invalid email address format.")
        return cleaned

    @field_validator("acknowledge_fictional_demo")
    @classmethod
    def require_demo_ack(cls, v: bool) -> bool:
        if not v:
            raise ValueError("Registration requires acknowledging fictional demonstration mode.")
        return v


class LoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=1, max_length=128)
    totp_code: str | None = Field(default=None, max_length=12)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, v: str) -> str:
        return v.strip().lower()


class MfaVerifyRequest(BaseModel):
    challenge_token: str = Field(min_length=16, max_length=2048)
    totp_code: str = Field(min_length=6, max_length=12)


class RefreshRequest(BaseModel):
    refresh_token: str = Field(min_length=16, max_length=512)


class PasswordRecoveryRequest(BaseModel):
    email: str = Field(min_length=5, max_length=255)


class PasswordRecoveryConfirmRequest(BaseModel):
    email: str = Field(min_length=5, max_length=255)
    reset_token: str = Field(min_length=16, max_length=255)
    new_password: str = Field(min_length=10, max_length=128)


class PreferencesUpdateRequest(BaseModel):
    preferred_language: Literal["en", "hi"] | None = None
    full_name: str | None = Field(default=None, min_length=2, max_length=200)
    full_name_hi: str | None = Field(default=None, max_length=200)


class PasswordChangeRequest(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=10, max_length=128)


class RoleScopeOut(BaseModel):
    role_code: str
    role_name: str
    role_name_hi: str
    jurisdiction_id: uuid.UUID | None
    jurisdiction_code: str | None
    jurisdiction_name_en: str | None


class UserMeOut(BaseModel):
    id: uuid.UUID
    email: str
    full_name: str
    full_name_hi: str | None
    preferred_language: str
    mfa_enabled: bool
    mfa_verified: bool
    is_demo_account: bool
    roles: list[RoleScopeOut]
    permissions: list[str]
    last_login_at: datetime | None


class TokenResponse(BaseModel):
    access_token: str | None = None
    refresh_token: str | None = None
    token_type: str = "bearer"
    expires_at: datetime | None = None
    mfa_required: bool = False
    challenge_token: str | None = None
    user: UserMeOut | None = None


class DemoOtpRequest(BaseModel):
    email: str | None = Field(default=None, min_length=5, max_length=255)
    cop_number: str | None = Field(default=None, min_length=3, max_length=64)
    phone_number: str = Field(min_length=8, max_length=20, pattern=r"^[+0-9\-\s]{8,20}$")


class DemoOtpVerifyRequest(BaseModel):
    email: str | None = Field(default=None, min_length=5, max_length=255)
    cop_number: str | None = Field(default=None, min_length=3, max_length=64)
    phone_number: str = Field(min_length=8, max_length=20, pattern=r"^[+0-9\-\s]{8,20}$")
    otp_code: str = Field(min_length=6, max_length=6, pattern=r"^\d{6}$")
