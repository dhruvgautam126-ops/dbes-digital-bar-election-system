"""Isolated benchmark worker ASGI app targeting ONLY dbes_sim_bench (never production/demo DB)."""

from contextlib import asynccontextmanager
from datetime import datetime, timezone
import os
import uuid

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import Boolean, CheckConstraint, DateTime, Integer, String, UniqueConstraint, create_engine, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

BENCH_DB_URL = os.environ.get("DBES_SIM_BENCH_DATABASE_URL", "")
if not BENCH_DB_URL or not BENCH_DB_URL.endswith("/dbes_sim_bench"):
    raise RuntimeError(
        "Safety abort: sim_bench_worker MUST only target the isolated 'dbes_sim_bench' database."
    )

POOL_SIZE = int(os.environ.get("DBES_BENCH_POOL_SIZE", "10"))
MAX_OVERFLOW = int(os.environ.get("DBES_BENCH_MAX_OVERFLOW", "20"))


class BenchBase(DeclarativeBase):
    pass


class SimBenchVoter(BenchBase):
    __tablename__ = "sim_bench_voters"

    voter_ref: Mapped[str] = mapped_column(String(48), primary_key=True)
    seat_code: Mapped[str] = mapped_column(String(24), nullable=False, index=True)
    eligible: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class SimBenchSelection(BenchBase):
    __tablename__ = "sim_bench_selections"
    __table_args__ = (
        UniqueConstraint("seat_code", "voter_ref", name="uq_sim_bench_one_per_voter_seat"),
        CheckConstraint("candidate_idx >= 1 AND candidate_idx <= 4", name="ck_sim_bench_cand_range"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    seat_code: Mapped[str] = mapped_column(String(24), nullable=False, index=True)
    voter_ref: Mapped[str] = mapped_column(String(48), nullable=False)
    candidate_idx: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )


engine = create_engine(
    BENCH_DB_URL,
    pool_pre_ping=False,
    pool_size=POOL_SIZE,
    max_overflow=MAX_OVERFLOW,
    future=True,
)


class SimSelectionPayload(BaseModel):
    seat_code: str = Field(min_length=4, max_length=24)
    voter_ref: str = Field(min_length=4, max_length=48)
    candidate_idx: int = Field(ge=1, le=4)


class SimBatchPayload(BaseModel):
    items: list[SimSelectionPayload] = Field(min_length=1, max_length=500)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    yield
    engine.dispose()


app = FastAPI(
    title="DBES Isolated 28K Benchmark Worker (Simulation Only)",
    lifespan=lifespan,
)


@app.get("/health")
def bench_health():
    with engine.connect() as conn:
        conn.execute(text("SELECT 1"))
    return {"status": "ok", "database": "dbes_sim_bench", "pool_size": POOL_SIZE}


@app.post("/sim-select", status_code=201)
def record_sim_selection(payload: SimSelectionPayload):
    """Persist one isolated simulation pick with single-round-trip eligibility + uniqueness check."""
    stmt = text(
        """
        INSERT INTO sim_bench_selections (id, seat_code, voter_ref, candidate_idx, created_at)
        SELECT gen_random_uuid(), v.seat_code, v.voter_ref, :candidate_idx, now()
        FROM sim_bench_voters v
        WHERE v.voter_ref = :voter_ref AND v.seat_code = :seat_code AND v.eligible = true
        RETURNING id
        """
    )
    try:
        with engine.begin() as conn:
            inserted_id = conn.execute(
                stmt,
                {
                    "seat_code": payload.seat_code,
                    "voter_ref": payload.voter_ref,
                    "candidate_idx": payload.candidate_idx,
                },
            ).scalar_one_or_none()
    except IntegrityError:
        raise HTTPException(status_code=409, detail="duplicate_simulated_voter_blocked")

    if inserted_id is None:
        raise HTTPException(status_code=403, detail="voter_not_on_seat_roll")
    return {"recorded": True, "seat_code": payload.seat_code, "candidate_idx": payload.candidate_idx}


@app.post("/sim-batch", status_code=201)
def record_sim_batch(payload: SimBatchPayload):
    """Persist an atomic cohort of simulation picks validated against sim_bench_voters."""
    stmt = text(
        """
        INSERT INTO sim_bench_selections (id, seat_code, voter_ref, candidate_idx, created_at)
        SELECT gen_random_uuid(), v.seat_code, v.voter_ref, :candidate_idx, now()
        FROM sim_bench_voters v
        WHERE v.voter_ref = :voter_ref AND v.seat_code = :seat_code AND v.eligible = true
        """
    )
    params = [
        {"seat_code": it.seat_code, "voter_ref": it.voter_ref, "candidate_idx": it.candidate_idx}
        for it in payload.items
    ]
    try:
        with engine.begin() as conn:
            conn.execute(stmt, params)
    except IntegrityError:
        raise HTTPException(status_code=409, detail="duplicate_simulated_voter_in_batch")
    return {"recorded_count": len(params)}
