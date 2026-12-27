"""Fictional 7-seat election simulation & 28K-voter benchmark APIs (no live voting)."""

from typing import Literal
import uuid

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from app.core.audit_chain import record_audit_event
from app.core.exceptions import DBESError
from app.core.i18n import DEMO_DISCLAIMER
from app.core.rbac import AuthContext, enforce_jurisdiction_permission, get_current_context
from app.database import get_db
from app.results.models import TallyRun
from app.simulations.models import SimulationInteractiveEvent, SimulationScenario
from app.simulations.service import (
    SEAT_SPECIFICATIONS,
    SIM_SCENARIO_CODE,
    _seed_hash_shares,
    build_tally_summary_from_counts,
    simulate_cohort_wave,
)

router = APIRouter(prefix="/simulations", tags=["Fictional Simulation & Load Demo"])


class SelectionItem(BaseModel):
    seat_code: str = Field(min_length=3, max_length=48)
    candidate_id: uuid.UUID


class InteractiveSimulationRequest(BaseModel):
    action: Literal["my_pass", "simulate_cohort", "reset_zero", "restore_baseline"] = "my_pass"
    selections: list[SelectionItem] = Field(default_factory=list, max_length=7)
    seat_code: str = Field(default="ALL", max_length=48)
    candidate_id: uuid.UUID | None = None
    batch_count: int = Field(default=400, ge=1, le=4000)


class BenchmarkSyncRequest(BaseModel):
    benchmark_summary: dict
    live_tally_counts: dict[str, dict[str, int]] | None = None
    reconciliation_notes: str | None = Field(default=None, max_length=2000)


def _format_scenario_response(db: Session, scenario: SimulationScenario) -> dict:
    summary = build_tally_summary_from_counts(
        scenario.seat_definitions, scenario.live_tally_counts, scenario.voters_per_seat
    )
    cand_lookup: dict[str, str] = {}
    for seat in scenario.seat_definitions:
        for cand in seat["candidates"]:
            cand_lookup[cand["candidate_id"]] = cand["display_name_en"]

    seats_enriched = []
    for s in summary["posts"]:
        seat_def = next(x for x in scenario.seat_definitions if x["post_code"] == s["post_code"])
        cands_out = []
        seat_cast = s["simulated_cast"]
        for c in s["candidates"]:
            c_def = next(cd for cd in seat_def["candidates"] if cd["candidate_id"] == c["candidate_id"])
            pct = round((c["simulated_count"] / seat_cast) * 100, 1) if seat_cast > 0 else 0.0
            cands_out.append(
                {
                    **c,
                    "share_percent": pct,
                    "manifesto_summary_en": c_def["manifesto_summary_en"],
                    "manifesto_summary_hi": c_def["manifesto_summary_hi"],
                    "masked_enrollment_ref": c_def.get("masked_enrollment_ref"),
                }
            )
        sorted_cands = sorted(cands_out, key=lambda x: (-x["simulated_count"], x["ballot_serial_demo"]))
        leader = sorted_cands[0] if sorted_cands and sorted_cands[0]["simulated_count"] > 0 else None
        seats_enriched.append(
            {
                "seat_no": s["seat_no"],
                "post_code": s["post_code"],
                "post_title_en": s["post_title_en"],
                "post_title_hi": s["post_title_hi"],
                "voters_target": s["voters_target"],
                "simulated_cast": seat_cast,
                "remaining_capacity": max(0, s["voters_target"] - seat_cast),
                "turnout_percent": s["turnout_percent"],
                "leader_name": leader["name"] if leader else None,
                "candidates": cands_out,
            }
        )

    recent_events = db.execute(
        select(SimulationInteractiveEvent)
        .where(SimulationInteractiveEvent.scenario_id == scenario.id)
        .order_by(SimulationInteractiveEvent.created_at.desc())
        .limit(10)
    ).scalars().all()

    return {
        "scenario_id": scenario.id,
        "code": scenario.code,
        "election_id": scenario.election_id,
        "jurisdiction_id": scenario.jurisdiction_id,
        "tally_run_id": scenario.tally_run_id,
        "title_en": scenario.title_en,
        "title_hi": scenario.title_hi,
        "demo_mode": True,
        "live_voting_enabled": False,
        "run_mode": scenario.run_mode,
        "disclaimer_en": (
            f"{DEMO_DISCLAIMER['en']} Non-binding interactive & 28,000-voter load simulation only."
        ),
        "disclaimer_hi": f"{DEMO_DISCLAIMER['hi']} केवल काल्पनिक इंटरैक्टिव एवं 28,000-मतदाता लोड सिमुलेशन।",
        "seats_count": scenario.seats_count,
        "candidates_per_seat": scenario.candidates_per_seat,
        "voters_per_seat": scenario.voters_per_seat,
        "total_target_voters": scenario.total_target_voters,
        "total_simulated_cast": summary["simulated_turnout_count"],
        "overall_turnout_percent": summary["simulated_turnout_percent"],
        "interactive_selections_count": scenario.interactive_selections_count,
        "seats": seats_enriched,
        "recent_interactive_events": [
            {
                "id": ev.id,
                "seat_code": ev.seat_code,
                "candidate_id": ev.candidate_id,
                "candidate_name": cand_lookup.get(str(ev.candidate_id), "Candidate (Sim Demo)"),
                "simulated_batch_size": ev.simulated_batch_size,
                "note": ev.note,
                "created_at": ev.created_at,
            }
            for ev in recent_events
        ],
        "benchmark_summary": scenario.benchmark_summary or {},
    }


def _sync_tally_run(db: Session, scenario: SimulationScenario, summary: dict, note: str | None = None) -> None:
    if not scenario.tally_run_id:
        return
    run = db.execute(select(TallyRun).where(TallyRun.id == scenario.tally_run_id)).scalar_one_or_none()
    if run:
        run.aggregate_summary = summary
        flag_modified(run, "aggregate_summary")
        if note:
            run.reconciliation_notes = note


def _require_scenario(db: Session) -> SimulationScenario:
    scenario = db.execute(
        select(SimulationScenario).where(SimulationScenario.code == SIM_SCENARIO_CODE)
    ).scalar_one_or_none()
    if not scenario:
        raise DBESError(
            status_code=404,
            code="simulation_not_initialized",
            message_en="7-seat simulation scenario has not been seeded yet.",
        )
    return scenario


@router.get("/7-seats")
def get_seven_seat_simulation(db: Session = Depends(get_db)):
    """Privacy-safe overview of the 7-seat x 4-candidate x 4,000/seat simulation & benchmark."""
    scenario = _require_scenario(db)
    return _format_scenario_response(db, scenario)


@router.post("/7-seats/interactive", status_code=status.HTTP_200_OK)
def run_interactive_simulation(
    body: InteractiveSimulationRequest,
    ctx: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    """Run an authenticated non-binding interactive step, cohort wave, reset, or baseline restore."""
    scenario = _require_scenario(db)
    counts = {k: dict(v) for k, v in (scenario.live_tally_counts or {}).items()}
    seat_map = {s["post_code"]: s for s in scenario.seat_definitions}
    applied_total = 0
    note_msg = ""

    if body.action == "reset_zero":
        counts = {s["post_code"]: {c["candidate_id"]: 0 for c in s["candidates"]} for s in scenario.seat_definitions}
        note_msg = "Interactive simulation counts reset to 0 across all 7 seats."
        db.add(
            SimulationInteractiveEvent(
                scenario_id=scenario.id,
                actor_user_id=ctx.user.id,
                seat_code="ALL",
                candidate_id=uuid.UUID(scenario.seat_definitions[0]["candidates"][0]["candidate_id"]),
                simulated_batch_size=1,
                note=note_msg,
                is_demo=True,
            )
        )
    elif body.action == "restore_baseline":
        counts = {}
        for s in scenario.seat_definitions:
            shares = _seed_hash_shares(s["seat_no"])
            counts[s["post_code"]] = {
                c["candidate_id"]: shares[idx] for idx, c in enumerate(s["candidates"])
            }
        applied_total = scenario.total_target_voters
        note_msg = "Restored baseline 28,000-voter (4,000/seat x 7 seats) simulation counts."
    elif body.action == "simulate_cohort":
        targets = (
            list(seat_map.keys())
            if body.seat_code.upper() == "ALL"
            else [body.seat_code.upper()]
        )
        for code in targets:
            if code not in seat_map:
                raise DBESError(status_code=400, code="invalid_seat_code", message_en=f"Unknown seat {code}.")
            counts, applied = simulate_cohort_wave(
                counts,
                scenario.seat_definitions,
                seat_code=code,
                candidate_id=str(body.candidate_id) if body.candidate_id else None,
                batch_count=body.batch_count,
                voters_per_seat=scenario.voters_per_seat,
            )
            applied_total += applied
            if applied > 0:
                first_cand = str(body.candidate_id) if body.candidate_id else seat_map[code]["candidates"][0]["candidate_id"]
                db.add(
                    SimulationInteractiveEvent(
                        scenario_id=scenario.id,
                        actor_user_id=ctx.user.id,
                        seat_code=code,
                        candidate_id=uuid.UUID(first_cand),
                        simulated_batch_size=applied,
                        note=f"Simulated cohort +{applied} voters for {code} (fictional non-binding demo).",
                        is_demo=True,
                    )
                )
        scenario.interactive_selections_count += max(1, applied_total)
        note_msg = (
            f"Simulated +{applied_total} voters across {len(targets)} seat(s)."
            if applied_total > 0
            else "Selected seat(s) already at 4,000-voter capacity. Use Reset to replay from 0."
        )
    else:
        if not body.selections:
            raise DBESError(
                status_code=400,
                code="selections_required",
                message_en="Select at least one seat and candidate for interactive simulation.",
            )
        seen_seats: set[str] = set()
        recorded_seats: list[str] = []
        overflowed_seats: list[str] = []
        for sel in body.selections:
            code = sel.seat_code.upper()
            if code in seen_seats or code not in seat_map:
                raise DBESError(status_code=400, code="invalid_seat_selection", message_en=f"Invalid or duplicate seat {code}.")
            seen_seats.add(code)
            valid_cands = {c["candidate_id"] for c in seat_map[code]["candidates"]}
            cand_str = str(sel.candidate_id)
            if cand_str not in valid_cands:
                raise DBESError(status_code=400, code="invalid_candidate_for_seat", message_en=f"Candidate does not belong to {code}.")
            counts, applied = simulate_cohort_wave(
                counts,
                scenario.seat_definitions,
                seat_code=code,
                candidate_id=cand_str,
                batch_count=1,
                voters_per_seat=scenario.voters_per_seat,
            )
            applied_total += applied
            if applied == 0:
                overflowed_seats.append(code)
            recorded_seats.append(code)
            db.add(
                SimulationInteractiveEvent(
                    scenario_id=scenario.id,
                    actor_user_id=ctx.user.id,
                    seat_code=code,
                    candidate_id=sel.candidate_id,
                    simulated_batch_size=1,
                    note="Interactive single-voter walkthrough pass (non-binding demo).",
                    is_demo=True,
                )
            )
        scenario.interactive_selections_count += len(recorded_seats)
        if applied_total == len(recorded_seats):
            note_msg = f"Recorded interactive simulation pass across {len(recorded_seats)} seat(s)."
        elif applied_total > 0:
            note_msg = (
                f"Added +{applied_total} directly; seat(s) {', '.join(overflowed_seats)} already at 4,000 cap "
                "(recorded as walkthrough pass)."
            )
        else:
            note_msg = (
                f"Recorded walkthrough pass for {', '.join(recorded_seats)} "
                "(seats already hold full 4,000-voter cohort — click Reset to count from 0)."
            )

    scenario.live_tally_counts = counts
    flag_modified(scenario, "live_tally_counts")
    summary = build_tally_summary_from_counts(
        scenario.seat_definitions, counts, scenario.voters_per_seat
    )
    _sync_tally_run(db, scenario, summary, note=note_msg)

    record_audit_event(
        db,
        actor_user_id=ctx.user.id,
        actor_role_snapshot=ctx.role_snapshot(),
        jurisdiction_id=scenario.jurisdiction_id,
        action="fictional_simulation_updated",
        target_type="simulation_scenario",
        target_id=scenario.id,
        payload={
            "action": body.action,
            "applied_total": applied_total,
            "total_simulated_cast": summary["simulated_turnout_count"],
        },
        ip_address=ctx.ip_address,
        request_id=ctx.request_id,
    )
    db.commit()
    db.refresh(scenario)
    return {
        "message_en": note_msg,
        "applied_count": applied_total,
        "simulation": _format_scenario_response(db, scenario),
    }


@router.post("/7-seats/benchmark-sync", status_code=status.HTTP_200_OK)
def sync_isolated_benchmark_results(
    body: BenchmarkSyncRequest,
    ctx: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    """Persist verified isolated 28K benchmark telemetry into demo scenario & linked TallyRun."""
    scenario = _require_scenario(db)
    enforce_jurisdiction_permission(
        ctx, db, permission="results:prepare", jurisdiction_id=scenario.jurisdiction_id
    )
    scenario.benchmark_summary = body.benchmark_summary
    flag_modified(scenario, "benchmark_summary")
    if body.live_tally_counts is not None:
        scenario.live_tally_counts = body.live_tally_counts
        flag_modified(scenario, "live_tally_counts")
    summary = build_tally_summary_from_counts(
        scenario.seat_definitions, scenario.live_tally_counts, scenario.voters_per_seat
    )
    _sync_tally_run(db, scenario, summary, note=body.reconciliation_notes)
    record_audit_event(
        db,
        actor_user_id=ctx.user.id,
        actor_role_snapshot=ctx.role_snapshot(),
        jurisdiction_id=scenario.jurisdiction_id,
        action="simulation_benchmark_synced",
        target_type="simulation_scenario",
        target_id=scenario.id,
        payload={"total_simulated_cast": summary["simulated_turnout_count"]},
        ip_address=ctx.ip_address,
        request_id=ctx.request_id,
    )
    db.commit()
    db.refresh(scenario)
    return _format_scenario_response(db, scenario)
