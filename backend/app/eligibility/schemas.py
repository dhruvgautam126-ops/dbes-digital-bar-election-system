"""Pydantic schemas for human-verified eligibility reviews."""

from datetime import datetime
from typing import Literal
import uuid

from pydantic import BaseModel, Field


class EligibilityDecisionRequest(BaseModel):
    election_id: uuid.UUID
    verification_status: Literal[
        "under_review", "verified", "rejected", "additional_info_required"
    ]
    eligibility_status: Literal[
        "under_review", "verified", "rejected", "additional_info_required"
    ]
    checklist_state: dict[str, bool] = Field(default_factory=dict)
    decision_reason: str = Field(min_length=8, max_length=2000)


class EligibilityReviewOut(BaseModel):
    id: uuid.UUID
    advocate_id: uuid.UUID
    advocate_name: str
    bar_enrollment_number: str
    election_id: uuid.UUID
    jurisdiction_id: uuid.UUID
    assigned_officer_id: uuid.UUID | None
    automated_flags: list[dict]
    checklist_state: dict
    previous_status: str | None
    final_decision: str | None
    decision_reason: str | None
    decided_by_officer_id: uuid.UUID | None
    decided_at: datetime | None
    review_deadline_at: datetime | None
    is_human_verified: bool
    can_auto_reject: bool = False
