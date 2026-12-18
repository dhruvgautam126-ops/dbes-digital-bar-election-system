"""Pydantic schemas for user management, RBAC roles, and election officer appointments."""

from datetime import datetime
import uuid

from pydantic import BaseModel, Field


class RoleOut(BaseModel):
    id: uuid.UUID
    code: str
    name: str
    name_hi: str
    description: str
    is_restricted_mfa_required: bool


class UserDirectoryItem(BaseModel):
    id: uuid.UUID
    email: str
    full_name: str
    full_name_hi: str | None
    preferred_language: str
    mfa_enabled: bool
    is_active: bool
    roles: list[dict]
    created_at: datetime


class AssignRoleRequest(BaseModel):
    role_code: str = Field(min_length=2, max_length=64)
    jurisdiction_id: uuid.UUID | None = None
    reason: str = Field(min_length=5, max_length=255)


class AppointOfficerRequest(BaseModel):
    user_id: uuid.UUID
    jurisdiction_id: uuid.UUID
    officer_code: str = Field(min_length=3, max_length=40)
    designation_en: str = Field(min_length=3, max_length=120)
    designation_hi: str = Field(min_length=3, max_length=120)
    assignment_scope: str = Field(default="scrutiny_and_roll", max_length=80)
    max_active_reviews: int = Field(default=25, ge=1, le=200)
    role_code: str = Field(default="scrutiny_officer", max_length=64)


class OfficerOut(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    user_name: str
    user_email: str
    jurisdiction_id: uuid.UUID
    jurisdiction_code: str
    officer_code: str
    designation_en: str
    designation_hi: str
    assignment_scope: str
    max_active_reviews: int
    is_active: bool
    appointed_at: datetime
