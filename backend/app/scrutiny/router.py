"""Scrutiny dashboard summary, officer assignment, checklists, and objection management."""

from datetime import datetime, timedelta, timezone
from typing import Literal
import uuid

from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.advocates.models import Advocate
from app.appeals.models import Appeal
from app.core.audit_chain import record_audit_event
from app.core.exceptions import DBESError
from app.core.rbac import AuthContext, enforce_jurisdiction_permission, get_current_context
from app.core.security import sanitize_text
from app.database import get_db
from app.eligibility.models import EligibilityReview
from app.nominations.models import Nomination
from app.scrutiny.models import Objection, ScrutinyReview

router = APIRouter(prefix="/scrutiny", tags=["Scrutiny & Objections"])


class AssignReviewRequest(BaseModel):
    jurisdiction_id: uuid.UUID
    election_id: uuid.UUID | None = None
    target_type: Literal["advocate", "nomination", "electoral_roll"]
    target_id: uuid.UUID
    assigned_officer_id: uuid.UUID
    due_in_hours: int = Field(default=48, ge=1, le=720)


class ObjectionCreateRequest(BaseModel):
    election_id: uuid.UUID
    subject_type: Literal["electoral_roll", "nomination", "candidate"]
    subject_id: uuid.UUID
    title: str = Field(min_length=5, max_length=200)
    grounds: str = Field(min_length=10, max_length=3000)
    evidence_reference: str | None = Field(default=None, max_length=200)


class ObjectionResolveRequest(BaseModel):
    status: Literal["assigned", "upheld", "dismissed", "closed"]
    resolution_reason: str = Field(min_length=8, max_length=2000)


@router.get("/dashboard")
def get_scrutiny_dashboard(
    jurisdiction_id: uuid.UUID | None = Query(default=None),
    ctx: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    enforce_jurisdiction_permission(ctx, db, permission="scrutiny:review", jurisdiction_id=jurisdiction_id)
    target_jurs = [jurisdiction_id] if jurisdiction_id else list(ctx.allowed_jurisdictions)

    adv_stmt = select(Advocate.verification_status, func.count(Advocate.id)).group_by(Advocate.verification_status)
    obj_stmt = select(func.count(Objection.id)).where(Objection.status.in_(["filed", "assigned"]))
    app_stmt = select(func.count(Appeal.id)).where(Appeal.status.in_(["appeal_pending", "under_review"]))
    nom_stmt = select(func.count(Nomination.id)).where(Nomination.scrutiny_status.in_(["submitted", "under_review"]))

    if target_jurs:
        adv_stmt = adv_stmt.where(Advocate.primary_jurisdiction_id.in_(target_jurs))
        obj_stmt = obj_stmt.where(Objection.jurisdiction_id.in_(target_jurs))
        app_stmt = app_stmt.where(Appeal.jurisdiction_id.in_(target_jurs))
        nom_stmt = nom_stmt.where(Nomination.jurisdiction_id.in_(target_jurs))

    status_counts = {row[0]: row[1] for row in db.execute(adv_stmt).all()}
    return {
        "jurisdictions_scoped": [str(j) for j in target_jurs],
        "advocate_status_counts": status_counts,
        "open_objections": db.execute(obj_stmt).scalar_one(),
        "pending_appeals": db.execute(app_stmt).scalar_one(),
        "pending_nominations": db.execute(nom_stmt).scalar_one(),
        "human_decision_policy": "Advisory checks never auto-reject. Human officer decision mandatory.",
    }


@router.get("/reviews")
def list_scrutiny_assignments(
    jurisdiction_id: uuid.UUID | None = Query(default=None),
    ctx: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    enforce_jurisdiction_permission(ctx, db, permission="scrutiny:review", jurisdiction_id=jurisdiction_id)
    stmt = select(ScrutinyReview)
    if jurisdiction_id is not None:
        stmt = stmt.where(ScrutinyReview.jurisdiction_id == jurisdiction_id)
    elif not ctx.is_global_admin:
        stmt = stmt.where(ScrutinyReview.jurisdiction_id.in_(ctx.allowed_jurisdictions))
    rows = db.execute(stmt.order_by(ScrutinyReview.created_at.desc())).scalars().all()
    return [
        {
            "id": r.id,
            "jurisdiction_id": r.jurisdiction_id,
            "election_id": r.election_id,
            "target_type": r.target_type,
            "target_id": r.target_id,
            "assigned_officer_id": r.assigned_officer_id,
            "reviewer_officer_id": r.reviewer_officer_id,
            "discrepancy_flags": r.discrepancy_flags,
            "checklist_items": r.checklist_items,
            "outcome": r.outcome,
            "outcome_reason": r.outcome_reason,
            "due_at": r.due_at,
            "completed_at": r.completed_at,
        }
        for r in rows
    ]


@router.post("/assignments", status_code=status.HTTP_201_CREATED)
def assign_scrutiny_review(
    body: AssignReviewRequest,
    ctx: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    enforce_jurisdiction_permission(
        ctx, db, permission="scrutiny:assign", jurisdiction_id=body.jurisdiction_id
    )
    review = ScrutinyReview(
        jurisdiction_id=body.jurisdiction_id,
        election_id=body.election_id,
        target_type=body.target_type,
        target_id=body.target_id,
        assigned_officer_id=body.assigned_officer_id,
        due_at=datetime.now(timezone.utc) + timedelta(hours=body.due_in_hours),
        outcome="under_review",
    )
    db.add(review)
    if body.target_type == "advocate":
        elig_rev = db.execute(
            select(EligibilityReview).where(EligibilityReview.advocate_id == body.target_id)
        ).scalar_one_or_none()
        if elig_rev:
            elig_rev.assigned_officer_id = body.assigned_officer_id
            elig_rev.review_deadline_at = review.due_at
    db.flush()

    record_audit_event(
        db,
        actor_user_id=ctx.user.id,
        actor_role_snapshot=ctx.role_snapshot(),
        jurisdiction_id=body.jurisdiction_id,
        action="scrutiny_review_assigned",
        target_type="scrutiny_review",
        target_id=review.id,
        payload={"assigned_officer_id": str(body.assigned_officer_id), "due_at": str(review.due_at)},
        ip_address=ctx.ip_address,
        request_id=ctx.request_id,
    )
    db.commit()
    return {"id": review.id, "assigned_officer_id": review.assigned_officer_id, "due_at": review.due_at}


@router.get("/objections")
def list_objections(
    jurisdiction_id: uuid.UUID | None = Query(default=None),
    ctx: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    if ctx.role_codes == {"advocate"}:
        stmt = select(Objection).where(Objection.filed_by_user_id == ctx.user.id)
    else:
        enforce_jurisdiction_permission(ctx, db, permission="scrutiny:review", jurisdiction_id=jurisdiction_id)
        stmt = select(Objection)
        if jurisdiction_id is not None:
            stmt = stmt.where(Objection.jurisdiction_id == jurisdiction_id)
        elif not ctx.is_global_admin:
            stmt = stmt.where(Objection.jurisdiction_id.in_(ctx.allowed_jurisdictions))

    rows = db.execute(stmt.order_by(Objection.created_at.desc())).scalars().all()
    return [
        {
            "id": o.id,
            "jurisdiction_id": o.jurisdiction_id,
            "election_id": o.election_id,
            "subject_type": o.subject_type,
            "subject_id": o.subject_id,
            "title": o.title,
            "grounds": o.grounds,
            "evidence_reference": o.evidence_reference,
            "status": o.status,
            "resolution_reason": o.resolution_reason,
            "resolved_at": o.resolved_at,
            "created_at": o.created_at,
        }
        for o in rows
    ]


@router.post("/objections", status_code=status.HTTP_201_CREATED)
def file_objection(
    body: ObjectionCreateRequest,
    ctx: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    from app.elections.models import Election

    election = db.execute(select(Election).where(Election.id == body.election_id)).scalar_one_or_none()
    if not election:
        raise DBESError(status_code=404, code="election_not_found", message_en="Election not found.")

    if not ctx.is_global_admin and election.jurisdiction_id not in ctx.allowed_jurisdictions:
        raise DBESError(
            status_code=403,
            code="cross_jurisdiction_denied",
            message_en="Cannot file objection outside your authorized jurisdiction.",
        )

    obj = Objection(
        jurisdiction_id=election.jurisdiction_id,
        election_id=election.id,
        filed_by_user_id=ctx.user.id,
        subject_type=body.subject_type,
        subject_id=body.subject_id,
        title=sanitize_text(body.title) or body.title,
        grounds=sanitize_text(body.grounds) or body.grounds,
        evidence_reference=sanitize_text(body.evidence_reference),
        status="filed",
    )
    db.add(obj)
    db.flush()

    record_audit_event(
        db,
        actor_user_id=ctx.user.id,
        actor_role_snapshot=ctx.role_snapshot(),
        jurisdiction_id=election.jurisdiction_id,
        action="objection_filed",
        target_type="objection",
        target_id=obj.id,
        payload={"subject_type": body.subject_type, "title": obj.title},
        ip_address=ctx.ip_address,
        request_id=ctx.request_id,
    )
    db.commit()
    return {"id": obj.id, "status": obj.status}


@router.post("/objections/{objection_id}/resolve")
def resolve_objection(
    objection_id: uuid.UUID,
    body: ObjectionResolveRequest,
    ctx: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    obj = db.execute(select(Objection).where(Objection.id == objection_id)).scalar_one_or_none()
    if not obj:
        raise DBESError(status_code=404, code="objection_not_found", message_en="Objection not found.")
    enforce_jurisdiction_permission(
        ctx, db, permission="scrutiny:review", jurisdiction_id=obj.jurisdiction_id
    )
    obj.status = body.status
    obj.resolution_reason = sanitize_text(body.resolution_reason)
    obj.resolved_by_officer_id = ctx.user.id
    obj.resolved_at = datetime.now(timezone.utc)

    record_audit_event(
        db,
        actor_user_id=ctx.user.id,
        actor_role_snapshot=ctx.role_snapshot(),
        jurisdiction_id=obj.jurisdiction_id,
        action="objection_resolved",
        target_type="objection",
        target_id=obj.id,
        payload={"status": obj.status, "reason": obj.resolution_reason},
        ip_address=ctx.ip_address,
        request_id=ctx.request_id,
    )
    db.commit()
    return {"id": obj.id, "status": obj.status, "resolution_reason": obj.resolution_reason}
