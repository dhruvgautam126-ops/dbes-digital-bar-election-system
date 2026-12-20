"""SQLAlchemy models for fictional 7-seat interactive simulations and isolated 28K load benchmarks."""

from datetime import datetime
import uuid

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base, TimestampMixin, new_uuid, utcnow


class SimulationScenario(Base, TimestampMixin):
    """Stores a fictional multi-seat simulation configuration, live sandbox counts, and benchmark stats."""

    __tablename__ = "simulation_scenarios"
    __table_args__ = (
        CheckConstraint("is_demo = true", name="simulation_scenario_demo_only"),
        CheckConstraint("run_mode = 'fictional_simulation_only'", name="simulation_scenario_mode_only"),
        CheckConstraint("seats_count >= 1 AND candidates_per_seat >= 2", name="simulation_counts_valid"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=new_uuid)
    code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    jurisdiction_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("jurisdictions.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    election_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("elections.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    tally_run_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tally_runs.id", ondelete="SET NULL"), nullable=True
    )
    title_en: Mapped[str] = mapped_column(String(220), nullable=False)
    title_hi: Mapped[str] = mapped_column(String(220), nullable=False)
    seats_count: Mapped[int] = mapped_column(Integer, default=7, nullable=False)
    candidates_per_seat: Mapped[int] = mapped_column(Integer, default=4, nullable=False)
    voters_per_seat: Mapped[int] = mapped_column(Integer, default=4000, nullable=False)
    total_target_voters: Mapped[int] = mapped_column(Integer, default=28000, nullable=False)

    seat_definitions: Mapped[list] = mapped_column(JSONB, default=list, nullable=False)
    live_tally_counts: Mapped[dict] = mapped_column(JSONB, default=dict, nullable=False)
    interactive_selections_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    benchmark_summary: Mapped[dict] = mapped_column(JSONB, default=dict, nullable=False)

    run_mode: Mapped[str] = mapped_column(String(32), default="fictional_simulation_only", nullable=False)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class SimulationInteractiveEvent(Base):
    """Records individual non-binding interactive simulation clicks from Voter/Admin UI."""

    __tablename__ = "simulation_interactive_events"
    __table_args__ = (
        CheckConstraint("is_demo = true", name="simulation_event_demo_only"),
        CheckConstraint("simulated_batch_size >= 1 AND simulated_batch_size <= 28000", name="simulation_batch_range"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=new_uuid)
    scenario_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("simulation_scenarios.id", ondelete="CASCADE"), nullable=False, index=True
    )
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    seat_code: Mapped[str] = mapped_column(String(48), nullable=False)
    candidate_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    simulated_batch_size: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
