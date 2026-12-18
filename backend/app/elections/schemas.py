"""Pydantic schemas for elections, schedules, roll entries, and public notices."""

from datetime import datetime
from typing import Literal
import uuid

from pydantic import BaseModel, Field


class ElectionCreateRequest(BaseModel):
    jurisdiction_id: uuid.UUID
    ruleset_id: uuid.UUID | None = None
    code: str = Field(min_length=4, max_length=48, pattern=r"^[A-Za-z0-9\-_]+$")
    title_en: str = Field(min_length=5, max_length=220)
    title_hi: str = Field(min_length=5, max_length=220)
    description_en: str = Field(min_length=5, max_length=3000)
    description_hi: str = Field(min_length=5, max_length=3000)
    election_year: int = Field(ge=2020, le=2035)
    status: Literal[
        "draft",
        "announced",
        "nomination_open",
        "scrutiny",
        "published_roll",
        "demonstration_completed",
        "certified_demo",
        "archived",
    ] = "announced"
    schedule_events: list[dict] = Field(default_factory=list)
    posts_config: list[dict] = Field(default_factory=list)


class ElectionUpdateRequest(BaseModel):
    status: Literal[
        "draft",
        "announced",
        "nomination_open",
        "scrutiny",
        "published_roll",
        "demonstration_completed",
        "certified_demo",
        "archived",
    ] | None = None
    title_en: str | None = Field(default=None, min_length=5, max_length=220)
    title_hi: str | None = Field(default=None, min_length=5, max_length=220)
    schedule_events: list[dict] | None = None


class NoticeCreateRequest(BaseModel):
    notice_number: str = Field(min_length=4, max_length=64)
    notice_type: Literal["announcement", "schedule", "roll_notice", "result_notice", "circular"]
    title_en: str = Field(min_length=5, max_length=240)
    title_hi: str = Field(min_length=5, max_length=240)
    body_en: str = Field(min_length=10, max_length=5000)
    body_hi: str = Field(min_length=10, max_length=5000)
    attachment_demo_name: str | None = Field(default=None, max_length=200)
    is_published: bool = True


class ElectionOut(BaseModel):
    id: uuid.UUID
    jurisdiction_id: uuid.UUID
    jurisdiction_code: str
    ruleset_id: uuid.UUID
    code: str
    title_en: str
    title_hi: str
    description_en: str
    description_hi: str
    election_year: int
    status: str
    schedule_events: list[dict]
    posts_config: list[dict]
    is_demo: bool
    created_at: datetime
