"""Appeals model preserving immutable snapshots of prior decisions."""

from datetime import datetime
import uuid

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base, TimestampMixin, new_uuid


class Appeal(Base, TimestampMixin):
    __tablename__ = "appeals"
    __table_args__ = (
        CheckConstraint(
            "source_decision_type IN ('eligibility', 'verification', 'nomination', 'objection')",
            name="appeal_source_type_valid",
        ),
        CheckConstraint(
            "status IN ('appeal_pending', 'under_review', 'allowed', 'dismissed')",
            name="appeal_status_valid",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=new_uuid)
    jurisdiction_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("jurisdictions.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    election_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("elections.id", ondelete="SET NULL"), nullable=True
    )
    appellant_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    advocate_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("advocates.id", ondelete="SET NULL"), nullable=True
    )
    source_decision_type: Mapped[str] = mapped_column(String(32), nullable=False)
    source_decision_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    previous_decision_snapshot: Mapped[dict] = mapped_column(JSONB, nullable=False)

    grounds: Mapped[str] = mapped_column(Text, nullable=False)
    evidence_reference: Mapped[str | None] = mapped_column(String(200), nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="appeal_pending", nullable=False)

    appellate_officer_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    decision_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
