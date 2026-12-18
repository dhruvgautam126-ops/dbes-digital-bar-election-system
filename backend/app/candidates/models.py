"""Candidate profiles and public directory entries."""

import uuid

from sqlalchemy import Boolean, CheckConstraint, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base, TimestampMixin, new_uuid


class Candidate(Base, TimestampMixin):
    __tablename__ = "candidates"
    __table_args__ = (
        UniqueConstraint("election_id", "advocate_id", "post_code", name="uq_candidate_election_post"),
        CheckConstraint(
            "status IN ('nominated', 'under_scrutiny', 'approved', 'rejected', 'withdrawn')",
            name="candidate_status_valid",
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
    post_code: Mapped[str] = mapped_column(String(48), nullable=False)
    post_title_en: Mapped[str] = mapped_column(String(140), nullable=False)
    post_title_hi: Mapped[str] = mapped_column(String(140), nullable=False)
    display_name_en: Mapped[str] = mapped_column(String(200), nullable=False)
    display_name_hi: Mapped[str] = mapped_column(String(200), nullable=False)
    ballot_serial_demo: Mapped[int | None] = mapped_column(Integer, nullable=True)
    manifesto_summary_en: Mapped[str] = mapped_column(Text, nullable=False)
    manifesto_summary_hi: Mapped[str] = mapped_column(Text, nullable=False)
    public_profile_approved: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="nominated", nullable=False)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
