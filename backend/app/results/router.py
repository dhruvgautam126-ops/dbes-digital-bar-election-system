"""Fictional demonstration tally runs, reconciliation, and dual-officer result certification."""

from datetime import datetime, timezone
from typing import Literal
import uuid

from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.audit_chain import record_audit_event
from app.core.exceptions import DBESError
from app.core.rbac import AuthContext, enforce_jurisdiction_permission, get_current_context
from app.core.security import sanitize_text
from app.database import get_db
from app.elections.models import Election
from app.results.models import CertifiedResult, TallyRun

router = APIRouter(prefix="/results", tags=["Results & Certification Workflow (Demo Only)"])


class TallyRunCreateRequest(BaseModel):
    election_id: uuid.UUID
    run_label: str = Field(min_length=4, max_length=120)
    aggregate_summary: dict
    discrepancy_count: int = Field(default=0, ge=0, le=10000)
    reconciliation_notes: str | None = Field(default=None, max_length=2000)


class CertifiedResultCreateRequest(BaseModel):
    election_id: uuid.UUID
    tally_run_id: uuid.UUID
    result_summary: dict


class ResultTransitionNote(BaseModel):
    note: str = Field(min_length=5, max_length=1000)


@router.get("/tally-runs")
def list_tally_runs(
    jurisdiction_id: uuid.UUID | None = Query(default=None),
    election_id: uuid.UUID | None = Query(default=None),
    ctx: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    enforce_jurisdiction_permission(ctx, db, permission="results:read", jurisdiction_id=jurisdiction_id)
    stmt = select(TallyRun)
    if jurisdiction_id is not None:
        stmt = stmt.where(TallyRun.jurisdiction_id == jurisdiction_id)
    elif not ctx.is_global_admin:
        stmt = stmt.where(TallyRun.jurisdiction_id.in_(ctx.allowed_jurisdictions))
    if election_id is not None:
        stmt = stmt.where(TallyRun.election_id == election_id)
    rows = db.execute(stmt.order_by(TallyRun.created_at.desc())).scalars().all()
    return [
        {
            "id": r.id,
            "jurisdiction_id": r.jurisdiction_id,
            "election_id": r.election_id,
            "run_label": r.run_label,
            "run_mode": r.run_mode,
            "aggregate_summary": r.aggregate_summary,
            "discrepancy_count": r.discrepancy_count,
            "reconciliation_notes": r.reconciliation_notes,
            "prepared_by_officer_id": r.prepared_by_officer_id,
            "created_at": r.created_at,
        }
        for r in rows
    ]


@router.post("/tally-runs", status_code=status.HTTP_201_CREATED)
def create_demo_tally_run(
    body: TallyRunCreateRequest,
    ctx: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    election = db.execute(select(Election).where(Election.id == body.election_id)).scalar_one_or_none()
    if not election:
        raise DBESError(status_code=404, code="election_not_found", message_en="Election not found.")
    enforce_jurisdiction_permission(
        ctx, db, permission="results:prepare", jurisdiction_id=election.jurisdiction_id
    )
    run = TallyRun(
        jurisdiction_id=election.jurisdiction_id,
        election_id=election.id,
        run_label=sanitize_text(body.run_label) or body.run_label,
        run_mode="fictional_simulation_only",
        aggregate_summary=body.aggregate_summary,
        discrepancy_count=body.discrepancy_count,
        reconciliation_notes=sanitize_text(body.reconciliation_notes),
        prepared_by_officer_id=ctx.user.id,
    )
    db.add(run)
    db.flush()

    record_audit_event(
        db,
        actor_user_id=ctx.user.id,
        actor_role_snapshot=ctx.role_snapshot(),
        jurisdiction_id=election.jurisdiction_id,
        action="fictional_tally_run_recorded",
        target_type="tally_run",
        target_id=run.id,
        payload={"run_label": run.run_label, "discrepancy_count": run.discrepancy_count},
        ip_address=ctx.ip_address,
        request_id=ctx.request_id,
    )
    db.commit()
    return {"id": run.id, "run_mode": run.run_mode, "run_label": run.run_label}


@router.get("/certified")
def list_certified_results(
    jurisdiction_id: uuid.UUID | None = Query(default=None),
    ctx: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    enforce_jurisdiction_permission(ctx, db, permission="results:read", jurisdiction_id=jurisdiction_id)
    stmt = select(CertifiedResult)
    if jurisdiction_id is not None:
        stmt = stmt.where(CertifiedResult.jurisdiction_id == jurisdiction_id)
    elif not ctx.is_global_admin:
        stmt = stmt.where(CertifiedResult.jurisdiction_id.in_(ctx.allowed_jurisdictions))
    rows = db.execute(stmt.order_by(CertifiedResult.created_at.desc())).scalars().all()
    return [
        {
            "id": r.id,
            "jurisdiction_id": r.jurisdiction_id,
            "election_id": r.election_id,
            "tally_run_id": r.tally_run_id,
            "status": r.status,
            "result_summary": r.result_summary,
            "disclaimer_en": r.disclaimer_en,
            "disclaimer_hi": r.disclaimer_hi,
            "prepared_by_officer_id": r.prepared_by_officer_id,
            "verified_by_officer_id": r.verified_by_officer_id,
            "certified_by_admin_id": r.certified_by_admin_id,
            "published_at": r.published_at,
            "created_at": r.created_at,
        }
        for r in rows
    ]


@router.post("/certified", status_code=status.HTTP_201_CREATED)
def initiate_result_workflow(
    body: CertifiedResultCreateRequest,
    ctx: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    election = db.execute(select(Election).where(Election.id == body.election_id)).scalar_one_or_none()
    run = db.execute(select(TallyRun).where(TallyRun.id == body.tally_run_id)).scalar_one_or_none()
    if not election or not run or run.election_id != election.id:
        raise DBESError(status_code=404, code="tally_run_not_found", message_en="Election or tally run not found.")
    enforce_jurisdiction_permission(
        ctx, db, permission="results:prepare", jurisdiction_id=election.jurisdiction_id
    )
    res = CertifiedResult(
        jurisdiction_id=election.jurisdiction_id,
        election_id=election.id,
        tally_run_id=run.id,
        status="draft",
        result_summary=body.result_summary,
        prepared_by_officer_id=ctx.user.id,
    )
    db.add(res)
    db.flush()

    ev = record_audit_event(
        db,
        actor_user_id=ctx.user.id,
        actor_role_snapshot=ctx.role_snapshot(),
        jurisdiction_id=election.jurisdiction_id,
        action="result_workflow_initiated",
        target_type="certified_result",
        target_id=res.id,
        payload={"tally_run_id": str(run.id)},
        ip_address=ctx.ip_address,
        request_id=ctx.request_id,
    )
    res.audit_event_id = ev.id
    db.commit()
    return {"id": res.id, "status": res.status}


@router.post("/certified/{result_id}/verify")
def verify_reconciliation_for_result(
    result_id: uuid.UUID,
    body: ResultTransitionNote,
    ctx: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    res = db.execute(select(CertifiedResult).where(CertifiedResult.id == result_id)).scalar_one_or_none()
    if not res:
        raise DBESError(status_code=404, code="result_not_found", message_en="Result record not found.")
    enforce_jurisdiction_permission(
        ctx, db, permission="results:verify", jurisdiction_id=res.jurisdiction_id
    )
    if res.prepared_by_officer_id == ctx.user.id:
        raise DBESError(
            status_code=403,
            code="separation_of_duties_violation",
            message_en="Reconciliation verifier must differ from the officer who prepared the result.",
        )
    res.verified_by_officer_id = ctx.user.id
    res.status = "reconciliation_verified"
    record_audit_event(
        db,
        actor_user_id=ctx.user.id,
        actor_role_snapshot=ctx.role_snapshot(),
        jurisdiction_id=res.jurisdiction_id,
        action="result_reconciliation_verified",
        target_type="certified_result",
        target_id=res.id,
        payload={"note": body.note},
        ip_address=ctx.ip_address,
        request_id=ctx.request_id,
    )
    db.commit()
    return {"id": res.id, "status": res.status}


@router.post("/certified/{result_id}/certify")
def certify_demo_result(
    result_id: uuid.UUID,
    body: ResultTransitionNote,
    ctx: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    res = db.execute(select(CertifiedResult).where(CertifiedResult.id == result_id)).scalar_one_or_none()
    if not res:
        raise DBESError(status_code=404, code="result_not_found", message_en="Result record not found.")
    enforce_jurisdiction_permission(
        ctx, db, permission="results:certify", jurisdiction_id=res.jurisdiction_id
    )
    if res.status != "reconciliation_verified":
        raise DBESError(
            status_code=400,
            code="reconciliation_required_before_certify",
            message_en="Result must complete independent reconciliation verification before certification.",
        )
    if res.prepared_by_officer_id == ctx.user.id:
        raise DBESError(
            status_code=403,
            code="separation_of_duties_violation",
            message_en="Certifying administrator must differ from preparing officer.",
        )
    res.certified_by_admin_id = ctx.user.id
    res.status = "certified_demo"
    ev = record_audit_event(
        db,
        actor_user_id=ctx.user.id,
        actor_role_snapshot=ctx.role_snapshot(),
        jurisdiction_id=res.jurisdiction_id,
        action="demo_result_certified",
        target_type="certified_result",
        target_id=res.id,
        payload={"note": body.note, "demo_only": True},
        ip_address=ctx.ip_address,
        request_id=ctx.request_id,
    )
    res.audit_event_id = ev.id
    db.commit()
    return {"id": res.id, "status": res.status}


@router.post("/certified/{result_id}/publish")
def publish_demo_result(
    result_id: uuid.UUID,
    body: ResultTransitionNote,
    ctx: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    res = db.execute(select(CertifiedResult).where(CertifiedResult.id == result_id)).scalar_one_or_none()
    if not res:
        raise DBESError(status_code=404, code="result_not_found", message_en="Result record not found.")
    enforce_jurisdiction_permission(
        ctx, db, permission="results:certify", jurisdiction_id=res.jurisdiction_id
    )
    if res.status not in ("certified_demo", "published"):
        raise DBESError(
            status_code=400,
            code="certification_required_before_publish",
            message_en="Result must be certified before public publication.",
        )
    res.status = "published"
    res.published_at = datetime.now(timezone.utc)
    election = db.execute(select(Election).where(Election.id == res.election_id)).scalar_one()
    election.status = "certified_demo"

    record_audit_event(
        db,
        actor_user_id=ctx.user.id,
        actor_role_snapshot=ctx.role_snapshot(),
        jurisdiction_id=res.jurisdiction_id,
        action="demo_result_published",
        target_type="certified_result",
        target_id=res.id,
        payload={"note": body.note, "published_at": res.published_at.isoformat()},
        ip_address=ctx.ip_address,
        request_id=ctx.request_id,
    )
    db.commit()
    return {"id": res.id, "status": res.status, "published_at": res.published_at}
