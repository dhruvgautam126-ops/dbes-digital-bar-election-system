"""Election lifecycle, schedule milestones, electoral roll entries, and public notices."""

from datetime import datetime
import uuid

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base, TimestampMixin, new_uuid, utcnow


class Election(Base, TimestampMixin):
    __tablename__ = "elections"
    __table_args__ = (
        CheckConstraint(
            "status IN ('draft','announced','nomination_open','scrutiny','published_roll','demonstration_completed','certified_demo','archived')",
            name="election_status_valid",
        ),
        CheckConstraint("is_demo = true", name="election_demo_only"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=new_uuid)
    jurisdiction_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("jurisdictions.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    ruleset_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("election_rulesets.id", ondelete="RESTRICT"), nullable=False
    )
    code: Mapped[str] = mapped_column(String(48), unique=True, nullable=False)
    title_en: Mapped[str] = mapped_column(String(220), nullable=False)
    title_hi: Mapped[str] = mapped_column(String(220), nullable=False)
    description_en: Mapped[str] = mapped_column(Text, nullable=False)
    description_hi: Mapped[str] = mapped_column(Text, nullable=False)
    election_year: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(40), default="announced", nullable=False, index=True)

    nomination_start_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    nomination_end_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    scrutiny_start_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    scrutiny_end_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    objection_deadline_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    final_roll_publish_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    schedule_events: Mapped[list] = mapped_column(JSONB, default=list, nullable=False)
    posts_config: Mapped[list] = mapped_column(JSONB, default=list, nullable=False)

    is_demo: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )


class ElectoralRollEntry(Base, TimestampMixin):
    __tablename__ = "electoral_roll_entries"
    __table_args__ = (
        UniqueConstraint("election_id", "advocate_id", name="uq_roll_election_advocate"),
        UniqueConstraint("election_id", "roll_serial_number", name="uq_roll_election_serial"),
        CheckConstraint(
            "roll_status IN ('provisional', 'approved', 'held', 'removed_with_reason')",
            name="roll_status_valid",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=new_uuid)
    election_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("elections.id", ondelete="CASCADE"), nullable=False, index=True
    )
    jurisdiction_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("jurisdictions.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    advocate_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("advocates.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    roll_serial_number: Mapped[str] = mapped_column(String(40), nullable=False)
    public_display_name: Mapped[str] = mapped_column(String(200), nullable=False)
    masked_enrollment_ref: Mapped[str] = mapped_column(String(64), nullable=False)
    eligibility_state: Mapped[str] = mapped_column(String(40), nullable=False)
    roll_status: Mapped[str] = mapped_column(String(32), default="provisional", nullable=False)
    verified_by_officer_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    verification_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class PublicNotice(Base, TimestampMixin):
    __tablename__ = "public_notices"
    __table_args__ = (
        CheckConstraint(
            "notice_type IN ('announcement', 'schedule', 'roll_notice', 'result_notice', 'circular')",
            name="notice_type_valid",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=new_uuid)
    jurisdiction_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("jurisdictions.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    election_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("elections.id", ondelete="SET NULL"), nullable=True
    )
    notice_number: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    notice_type: Mapped[str] = mapped_column(String(32), nullable=False)
    title_en: Mapped[str] = mapped_column(String(240), nullable=False)
    title_hi: Mapped[str] = mapped_column(String(240), nullable=False)
    body_en: Mapped[str] = mapped_column(Text, nullable=False)
    body_hi: Mapped[str] = mapped_column(Text, nullable=False)
    attachment_demo_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    is_published: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    published_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    published_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
