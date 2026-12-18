"""Human-verified eligibility reviews with advisory automated discrepancy flags."""

from datetime import datetime
import uuid

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base, TimestampMixin, new_uuid


class EligibilityReview(Base, TimestampMixin):
    __tablename__ = "eligibility_reviews"
    __table_args__ = (
        CheckConstraint(
            "is_human_verified = true OR final_decision IS NULL",
            name="eligibility_final_requires_human_reviewer",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=new_uuid)
    advocate_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("advocates.id", ondelete="CASCADE"), nullable=False, index=True
    )
    election_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("elections.id", ondelete="CASCADE"), nullable=False, index=True
    )
    jurisdiction_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("jurisdictions.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    assigned_officer_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    automated_flags: Mapped[list] = mapped_column(JSONB, default=list, nullable=False)
    checklist_state: Mapped[dict] = mapped_column(JSONB, default=dict, nullable=False)
    previous_status: Mapped[str | None] = mapped_column(String(40), nullable=True)
    recommended_status: Mapped[str | None] = mapped_column(String(40), nullable=True)
    final_decision: Mapped[str | None] = mapped_column(String(40), nullable=True)
    decision_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    decided_by_officer_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    review_deadline_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    is_human_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
