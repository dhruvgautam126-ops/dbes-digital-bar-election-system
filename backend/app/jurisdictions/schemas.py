"""Pydantic schemas for jurisdictions and rulesets."""

from datetime import datetime
import uuid

from pydantic import BaseModel, Field


class JurisdictionOut(BaseModel):
    id: uuid.UUID
    code: str
    name_en: str
    name_hi: str
    jurisdiction_type: str
    state: str
    district: str | None
    statutory_reference_note: str
    description_en: str
    description_hi: str
    is_active: bool


class RulesetCreateRequest(BaseModel):
    title_en: str = Field(min_length=4, max_length=200)
    title_hi: str = Field(min_length=4, max_length=200)
    min_practice_years_voter: int = Field(ge=0, le=50)
    min_practice_years_candidate: int = Field(ge=0, le=50)
    requires_cop: bool = True
    requires_bar_dues_clearance: bool = False
    public_roll_publication_allowed: bool = False
    public_roll_fields: list[str] = Field(
        default_factory=lambda: ["roll_serial_number", "public_display_name", "masked_enrollment_ref", "eligibility_state"]
    )
    nomination_proposer_count: int = Field(ge=1, le=20)
    nomination_seconder_count: int = Field(ge=1, le=20)
    security_deposit_demo_inr: int = Field(ge=0, le=500000)
    objection_window_hours: int = Field(ge=12, le=720)
    appeal_window_hours: int = Field(ge=12, le=720)
    require_dual_certification: bool = True
    rule_notes_en: str = Field(min_length=5, max_length=2000)
    rule_notes_hi: str = Field(min_length=5, max_length=2000)


class RulesetOut(BaseModel):
    id: uuid.UUID
    jurisdiction_id: uuid.UUID
    version: int
    title_en: str
    title_hi: str
    min_practice_years_voter: int
    min_practice_years_candidate: int
    requires_cop: bool
    requires_bar_dues_clearance: bool
    public_roll_publication_allowed: bool
    public_roll_fields: list[str]
    nomination_proposer_count: int
    nomination_seconder_count: int
    security_deposit_demo_inr: int
    objection_window_hours: int
    appeal_window_hours: int
    require_dual_certification: bool
    rule_notes_en: str
    rule_notes_hi: str
    is_active: bool
    created_at: datetime
