"""Pydantic schemas for advocate profiles, demo documents, and status labels."""

from datetime import datetime
from typing import Literal
import uuid

from pydantic import BaseModel, Field


class AdvocateProfileUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=200)
    full_name_hi: str | None = Field(default=None, max_length=200)
    email: str | None = Field(default=None, min_length=5, max_length=255)
    phone_number_demo: str | None = Field(default=None, min_length=8, max_length=20)
    practice_city: str | None = Field(default=None, min_length=2, max_length=120)
    chamber_address_demo: str | None = Field(default=None, max_length=255)
    cop_number: str | None = Field(default=None, max_length=64)
    cop_valid_demo: bool | None = None
    bar_dues_cleared_demo: bool | None = None
    bio_en: str | None = Field(default=None, max_length=2000)
    bio_hi: str | None = Field(default=None, max_length=2000)
    accessibility_high_contrast: bool | None = None
    accessibility_font_scale: float | None = Field(default=None, ge=0.8, le=1.6)


class DocumentReviewRequest(BaseModel):
    review_status: Literal["pending", "accepted", "flagged", "rejected"]
    reviewer_note: str = Field(min_length=4, max_length=1000)


class AdvocateDocumentOut(BaseModel):
    id: uuid.UUID
    advocate_id: uuid.UUID
    jurisdiction_id: uuid.UUID
    document_type: str
    original_filename: str
    sha256_checksum: str
    mime_type: str
    file_size_bytes: int
    is_fictional_demo: bool
    review_status: str
    reviewer_note: str | None
    uploaded_at: datetime
    reviewed_at: datetime | None


class MemberProfileOut(BaseModel):
    roll_serial_number: str
    block_code: str
    pdf_serial_no: int
    source_pdf_name: str
    source_page_no: int
    source_generated_on: str
    chamber_no: str | None = None
    relation_type: str | None = None
    guardian_name: str | None = None
    enrollment_number: str | None = None
    ledger_no: str | None = None
    cop_number: str | None = None
    address_full: str | None = None
    mobile_raw: str | None = None
    voter_status_pdf: str = "Active"
    has_photo: bool = False
    photo_url: str | None = None


class AdvocateOut(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    full_name: str
    full_name_hi: str | None
    email: str
    phone_masked: str | None = None
    primary_jurisdiction_id: uuid.UUID
    jurisdiction_code: str
    jurisdiction_name_en: str
    jurisdiction_name_hi: str
    bar_enrollment_number: str
    state_bar_code: str
    cop_number: str | None
    enrollment_year: int
    practice_city: str
    chamber_address_demo: str | None
    bar_dues_cleared_demo: bool
    cop_valid_demo: bool
    bio_en: str | None
    bio_hi: str | None
    verification_status: str
    verification_label: dict[str, str]
    eligibility_status: str
    eligibility_label: dict[str, str]
    status_note: str | None
    accessibility_high_contrast: bool
    accessibility_font_scale: float
    is_demo_record: bool
    member_profile: MemberProfileOut | None = None
    documents: list[AdvocateDocumentOut] = []
    created_at: datetime
    updated_at: datetime
