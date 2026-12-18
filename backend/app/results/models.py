"""Fictional aggregate tally-run simulation and dual-officer result certification workflow."""

from datetime import datetime
import uuid

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base, TimestampMixin, new_uuid, utcnow


class TallyRun(Base):
    __tablename__ = "tally_runs"
    __table_args__ = (
        CheckConstraint(
            "run_mode = 'fictional_simulation_only'",
            name="tally_run_simulation_only",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=new_uuid)
    jurisdiction_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("jurisdictions.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    election_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("elections.id", ondelete="CASCADE"), nullable=False, index=True
    )
    run_label: Mapped[str] = mapped_column(String(120), nullable=False)
    run_mode: Mapped[str] = mapped_column(String(32), default="fictional_simulation_only", nullable=False)
    aggregate_summary: Mapped[dict] = mapped_column(JSONB, nullable=False)
    discrepancy_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    reconciliation_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    prepared_by_officer_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class CertifiedResult(Base, TimestampMixin):
    __tablename__ = "certified_results"
    __table_args__ = (
        CheckConstraint(
            "status IN ('draft', 'reconciliation_verified', 'certified_demo', 'published', 'superseded')",
            name="certified_result_status_valid",
        ),
        CheckConstraint(
            "certified_by_admin_id IS NULL OR certified_by_admin_id <> prepared_by_officer_id",
            name="certified_result_dual_control",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=new_uuid)
    jurisdiction_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("jurisdictions.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    election_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("elections.id", ondelete="CASCADE"), nullable=False, index=True
    )
    tally_run_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tally_runs.id", ondelete="RESTRICT"), nullable=False
    )
    status: Mapped[str] = mapped_column(String(32), default="draft", nullable=False)
    result_summary: Mapped[dict] = mapped_column(JSONB, nullable=False)
    disclaimer_en: Mapped[str] = mapped_column(
        Text,
        default="FICTIONAL DEMONSTRATION RESULT WORKFLOW ONLY — NOT LEGALLY BINDING.",
        nullable=False,
    )
    disclaimer_hi: Mapped[str] = mapped_column(
        Text,
        default="केवल काल्पनिक प्रदर्शन परिणाम कार्यप्रवाह — विधिक रूप से बाध्यकारी नहीं।",
        nullable=False,
    )
    prepared_by_officer_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    verified_by_officer_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    certified_by_admin_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    audit_event_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("audit_events.id", ondelete="SET NULL"), nullable=True
    )
