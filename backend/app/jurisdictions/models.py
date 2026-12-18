"""Jurisdictions (GBA & BCUP) and jurisdiction-specific election rulesets."""

import uuid

from sqlalchemy import Boolean, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base, TimestampMixin, new_uuid


class Jurisdiction(Base, TimestampMixin):
    __tablename__ = "jurisdictions"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=new_uuid)
    code: Mapped[str] = mapped_column(String(16), unique=True, nullable=False, index=True)
    name_en: Mapped[str] = mapped_column(String(200), nullable=False)
    name_hi: Mapped[str] = mapped_column(String(200), nullable=False)
    jurisdiction_type: Mapped[str] = mapped_column(String(40), nullable=False)
    state: Mapped[str] = mapped_column(String(80), default="Uttar Pradesh", nullable=False)
    district: Mapped[str | None] = mapped_column(String(80), nullable=True)
    statutory_reference_note: Mapped[str] = mapped_column(Text, nullable=False)
    description_en: Mapped[str] = mapped_column(Text, nullable=False)
    description_hi: Mapped[str] = mapped_column(Text, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class ElectionRuleset(Base, TimestampMixin):
    __tablename__ = "election_rulesets"
    __table_args__ = (
        UniqueConstraint("jurisdiction_id", "version", name="uq_ruleset_jurisdiction_version"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=new_uuid)
    jurisdiction_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("jurisdictions.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    title_en: Mapped[str] = mapped_column(String(200), nullable=False)
    title_hi: Mapped[str] = mapped_column(String(200), nullable=False)

    min_practice_years_voter: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    min_practice_years_candidate: Mapped[int] = mapped_column(Integer, default=5, nullable=False)
    requires_cop: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    requires_bar_dues_clearance: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    public_roll_publication_allowed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    public_roll_fields: Mapped[list] = mapped_column(
        JSONB,
        default=lambda: ["roll_serial_number", "public_display_name", "masked_enrollment_ref", "eligibility_state"],
        nullable=False,
    )
    nomination_proposer_count: Mapped[int] = mapped_column(Integer, default=2, nullable=False)
    nomination_seconder_count: Mapped[int] = mapped_column(Integer, default=2, nullable=False)
    security_deposit_demo_inr: Mapped[int] = mapped_column(Integer, default=1000, nullable=False)
    objection_window_hours: Mapped[int] = mapped_column(Integer, default=72, nullable=False)
    appeal_window_hours: Mapped[int] = mapped_column(Integer, default=72, nullable=False)
    require_dual_certification: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    rule_notes_en: Mapped[str] = mapped_column(Text, nullable=False)
    rule_notes_hi: Mapped[str] = mapped_column(Text, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
