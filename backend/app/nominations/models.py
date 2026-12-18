"""Candidate nominations and officer scrutiny status."""

from datetime import datetime
import uuid

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base, new_uuid, utcnow


class Nomination(Base):
    __tablename__ = "nominations"
    __table_args__ = (
        CheckConstraint(
            "scrutiny_status IN ('submitted', 'under_review', 'accepted', 'rejected', 'withdrawn')",
            name="nomination_scrutiny_status_valid",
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
        UUID(as_uuid=True), ForeignKey("advocates.id", ondelete="RESTRICT"), nullable=False
    )
    candidate_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("candidates.id", ondelete="SET NULL"), nullable=True
    )
    post_code: Mapped[str] = mapped_column(String(48), nullable=False)
    post_title_en: Mapped[str] = mapped_column(String(140), nullable=False)
    post_title_hi: Mapped[str] = mapped_column(String(140), nullable=False)
    proposer_advocate_ref: Mapped[str] = mapped_column(String(64), nullable=False)
    seconder_advocate_ref: Mapped[str] = mapped_column(String(64), nullable=False)
    affidavit_demo_doc_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("advocate_documents.id", ondelete="SET NULL"), nullable=True
    )
    scrutiny_status: Mapped[str] = mapped_column(String(32), default="submitted", nullable=False)
    scrutiny_officer_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    scrutiny_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    scrutinized_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    submitted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)
