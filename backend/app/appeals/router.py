"""Appeals workflow preserving immutable snapshots of prior decisions."""

from datetime import datetime, timezone
from typing import Literal
import uuid

from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import select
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
from app.notifications.models import Notification
from app.scrutiny.models import Objection

router = APIRouter(prefix="/appeals", tags=["Appeals"])


class AppealCreateRequest(BaseModel):
    source_decision_type: Literal["eligibility", "verification", "nomination", "objection"]
    source_decision_id: uuid.UUID
    grounds: str = Field(min_length=10, max_length=3000)
    evidence_reference: str | None = Field(default=None, max_length=200)


class AppealDecisionRequest(BaseModel):
    status: Literal["under_review", "allowed", "dismissed"]
    decision_reason: str = Field(min_length=8, max_length=2000)


@router.get("/")
def list_appeals(
    jurisdiction_id: uuid.UUID | None = Query(default=None),
    ctx: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    stmt = select(Appeal)
    if ctx.role_codes == {"advocate"}:
        stmt = stmt.where(Appeal.appellant_user_id == ctx.user.id)
    else:
        enforce_jurisdiction_permission(ctx, db, permission="scrutiny:review", jurisdiction_id=jurisdiction_id)
        if jurisdiction_id is not None:
            stmt = stmt.where(Appeal.jurisdiction_id == jurisdiction_id)
        elif not ctx.is_global_admin:
            stmt = stmt.where(Appeal.jurisdiction_id.in_(ctx.allowed_jurisdictions))

    rows = db.execute(stmt.order_by(Appeal.created_at.desc())).scalars().all()
    return [
        {
            "id": a.id,
            "jurisdiction_id": a.jurisdiction_id,
            "election_id": a.election_id,
            "appellant_user_id": a.appellant_user_id,
            "advocate_id": a.advocate_id,
            "source_decision_type": a.source_decision_type,
            "source_decision_id": a.source_decision_id,
            "previous_decision_snapshot": a.previous_decision_snapshot,
            "grounds": a.grounds,
            "evidence_reference": a.evidence_reference,
            "status": a.status,
            "appellate_officer_id": a.appellate_officer_id,
            "decision_reason": a.decision_reason,
            "decided_at": a.decided_at,
            "created_at": a.created_at,
        }
        for a in rows
    ]


@router.post("/", status_code=status.HTTP_201_CREATED)
def submit_appeal(
    body: AppealCreateRequest,
    ctx: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    """Submit an appeal while preserving an immutable snapshot of the prior decision."""
    adv = db.execute(select(Advocate).where(Advocate.user_id == ctx.user.id)).scalar_one_or_none()
    jurisdiction_id: uuid.UUID | None = None
    election_id: uuid.UUID | None = None
    snapshot: dict = {}

    if body.source_decision_type in ("eligibility", "verification"):
        rev = db.execute(
            select(EligibilityReview).where(EligibilityReview.id == body.source_decision_id)
        ).scalar_one_or_none()
        if rev:
            jurisdiction_id = rev.jurisdiction_id
            election_id = rev.election_id
            snapshot = {
                "final_decision": rev.final_decision,
                "decision_reason": rev.decision_reason,
                "decided_by_officer_id": str(rev.decided_by_officer_id) if rev.decided_by_officer_id else None,
                "decided_at": rev.decided_at.isoformat() if rev.decided_at else None,
                "advocate_verification_status": adv.verification_status if adv else None,
                "advocate_eligibility_status": adv.eligibility_status if adv else None,
            }
        elif adv and adv.id == body.source_decision_id:
            jurisdiction_id = adv.primary_jurisdiction_id
            snapshot = {
                "advocate_verification_status": adv.verification_status,
                "advocate_eligibility_status": adv.eligibility_status,
                "status_note": adv.status_note,
            }
        else:
            raise DBESError(status_code=404, code="source_decision_not_found", message_en="Original decision not found.")

        if adv and adv.primary_jurisdiction_id == jurisdiction_id:
            adv.eligibility_status = "appeal_pending"
            adv.verification_status = "appeal_pending"
            adv.status_note = "Appeal filed; prior decision preserved for appellate review."

    elif body.source_decision_type == "nomination":
        nom = db.execute(select(Nomination).where(Nomination.id == body.source_decision_id)).scalar_one_or_none()
        if not nom:
            raise DBESError(status_code=404, code="nomination_not_found", message_en="Original nomination not found.")
        jurisdiction_id = nom.jurisdiction_id
        election_id = nom.election_id
        snapshot = {
            "scrutiny_status": nom.scrutiny_status,
            "scrutiny_reason": nom.scrutiny_reason,
            "scrutiny_officer_id": str(nom.scrutiny_officer_id) if nom.scrutiny_officer_id else None,
            "scrutinized_at": nom.scrutinized_at.isoformat() if nom.scrutinized_at else None,
        }

    elif body.source_decision_type == "objection":
        obj = db.execute(select(Objection).where(Objection.id == body.source_decision_id)).scalar_one_or_none()
        if not obj:
            raise DBESError(status_code=404, code="objection_not_found", message_en="Original objection not found.")
        jurisdiction_id = obj.jurisdiction_id
        election_id = obj.election_id
        snapshot = {
            "status": obj.status,
            "resolution_reason": obj.resolution_reason,
            "resolved_at": obj.resolved_at.isoformat() if obj.resolved_at else None,
        }

    appeal = Appeal(
        jurisdiction_id=jurisdiction_id,
        election_id=election_id,
        appellant_user_id=ctx.user.id,
        advocate_id=adv.id if adv else None,
        source_decision_type=body.source_decision_type,
        source_decision_id=body.source_decision_id,
        previous_decision_snapshot=snapshot,
        grounds=sanitize_text(body.grounds) or body.grounds,
        evidence_reference=sanitize_text(body.evidence_reference),
        status="appeal_pending",
    )
    db.add(appeal)
    db.flush()

    record_audit_event(
        db,
        actor_user_id=ctx.user.id,
        actor_role_snapshot=ctx.role_snapshot(),
        jurisdiction_id=jurisdiction_id,
        action="appeal_submitted",
        target_type="appeal",
        target_id=appeal.id,
        payload={
            "source_decision_type": body.source_decision_type,
            "previous_decision_snapshot": snapshot,
        },
        ip_address=ctx.ip_address,
        request_id=ctx.request_id,
    )
    db.commit()
    return {
        "id": appeal.id,
        "status": appeal.status,
        "previous_decision_snapshot": appeal.previous_decision_snapshot,
    }


@router.post("/{appeal_id}/decide")
def decide_appeal(
    appeal_id: uuid.UUID,
    body: AppealDecisionRequest,
    ctx: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    appeal = db.execute(select(Appeal).where(Appeal.id == appeal_id)).scalar_one_or_none()
    if not appeal:
        raise DBESError(status_code=404, code="appeal_not_found", message_en="Appeal not found.")

    enforce_jurisdiction_permission(
        ctx, db, permission="scrutiny:decide_eligibility", jurisdiction_id=appeal.jurisdiction_id
    )
    clean_reason = sanitize_text(body.decision_reason) or body.decision_reason
    appeal.status = body.status
    appeal.appellate_officer_id = ctx.user.id
    appeal.decision_reason = clean_reason
    appeal.decided_at = datetime.now(timezone.utc)

    if appeal.advocate_id and body.status in ("allowed", "dismissed"):
        adv = db.execute(select(Advocate).where(Advocate.id == appeal.advocate_id)).scalar_one_or_none()
        if adv:
            new_state = "verified" if body.status == "allowed" else "rejected"
            adv.eligibility_status = new_state
            adv.verification_status = new_state
            adv.status_note = f"Appellate decision ({body.status}): {clean_reason}"

    db.add(
        Notification(
            user_id=appeal.appellant_user_id,
            jurisdiction_id=appeal.jurisdiction_id,
            category="appeal",
            title_en=f"Appeal Outcome: {body.status.replace('_', ' ').title()}",
            title_hi="अपील निर्णय अद्यतन",
            body_en=f"Appellate decision: {clean_reason}",
            body_hi=f"अपीलीय अधिकारी निर्णय: {clean_reason}",
            related_entity_type="appeal",
            related_entity_id=appeal.id,
        )
    )
    record_audit_event(
        db,
        actor_user_id=ctx.user.id,
        actor_role_snapshot=ctx.role_snapshot(),
        jurisdiction_id=appeal.jurisdiction_id,
        action="appeal_decided",
        target_type="appeal",
        target_id=appeal.id,
        payload={
            "outcome": body.status,
            "reason": clean_reason,
            "preserved_previous_snapshot": appeal.previous_decision_snapshot,
        },
        ip_address=ctx.ip_address,
        request_id=ctx.request_id,
    )
    db.commit()
    return {
        "id": appeal.id,
        "status": appeal.status,
        "previous_decision_snapshot": appeal.previous_decision_snapshot,
        "decision_reason": appeal.decision_reason,
    }
