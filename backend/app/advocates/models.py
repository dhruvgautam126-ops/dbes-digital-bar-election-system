"""Advocate personal identity records and fictional demonstration document records."""

from datetime import datetime
import uuid

from sqlalchemy import Boolean, CheckConstraint, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base, TimestampMixin, new_uuid, utcnow

ALLOWED_ADVOCATE_STATUSES = (
    "submitted",
    "under_review",
    "verified",
    "rejected",
    "additional_info_required",
    "appeal_pending",
)
_STATUS_SQL = ", ".join(f"'{s}'" for s in ALLOWED_ADVOCATE_STATUSES)


class Advocate(Base, TimestampMixin):
    __tablename__ = "advocates"
    __table_args__ = (
        CheckConstraint(f"verification_status IN ({_STATUS_SQL})", name="advocate_verification_status"),
        CheckConstraint(f"eligibility_status IN ({_STATUS_SQL})", name="advocate_eligibility_status"),
        CheckConstraint("is_demo_record = true", name="advocate_demo_record_only"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=new_uuid)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    primary_jurisdiction_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("jurisdictions.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    bar_enrollment_number: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    state_bar_code: Mapped[str] = mapped_column(String(32), default="UP-DEMO", nullable=False)
    cop_number: Mapped[str | None] = mapped_column(String(64), nullable=True)
    enrollment_year: Mapped[int] = mapped_column(Integer, nullable=False)
    practice_city: Mapped[str] = mapped_column(String(120), default="Ghaziabad", nullable=False)
    chamber_address_demo: Mapped[str | None] = mapped_column(String(255), nullable=True)
    bar_dues_cleared_demo: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    cop_valid_demo: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    bio_en: Mapped[str | None] = mapped_column(Text, nullable=True)
    bio_hi: Mapped[str | None] = mapped_column(Text, nullable=True)

    verification_status: Mapped[str] = mapped_column(String(40), default="submitted", nullable=False, index=True)
    eligibility_status: Mapped[str] = mapped_column(String(40), default="submitted", nullable=False, index=True)
    status_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    last_reviewed_by_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    last_reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    accessibility_high_contrast: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    accessibility_font_scale: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)
    is_demo_record: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class AdvocateDocument(Base):
    __tablename__ = "advocate_documents"
    __table_args__ = (
        CheckConstraint("is_fictional_demo = true", name="fictional_demo_doc_only"),
        CheckConstraint(
            "review_status IN ('pending', 'accepted', 'flagged', 'rejected')",
            name="advocate_doc_review_status",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=new_uuid)
    advocate_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("advocates.id", ondelete="CASCADE"), nullable=False, index=True
    )
    jurisdiction_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("jurisdictions.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    document_type: Mapped[str] = mapped_column(String(64), nullable=False)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    storage_key: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    sha256_checksum: Mapped[str] = mapped_column(String(64), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(100), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    is_fictional_demo: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    review_status: Mapped[str] = mapped_column(String(24), default="pending", nullable=False)
    reviewer_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    uploaded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    reviewed_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
