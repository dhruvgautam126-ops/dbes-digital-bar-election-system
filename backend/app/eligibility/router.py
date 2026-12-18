"""Eligibility advisory check and human-only determination endpoints."""

from datetime import datetime, timedelta, timezone
import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.advocates.models import Advocate
from app.auth.models import User
from app.core.audit_chain import record_audit_event
from app.core.exceptions import DBESError
from app.core.rbac import AuthContext, enforce_jurisdiction_permission, get_current_context
from app.core.security import mask_enrollment_ref, sanitize_text
from app.database import get_db
from app.elections.models import Election, ElectoralRollEntry
from app.eligibility.models import EligibilityReview
from app.eligibility.schemas import EligibilityDecisionRequest, EligibilityReviewOut
from app.eligibility.service import compute_advisory_flags
from app.jurisdictions.models import ElectionRuleset
from app.notifications.models import Notification

router = APIRouter(prefix="/eligibility", tags=["Eligibility & Human Verification"])


def _serialize_review(db: Session, rev: EligibilityReview) -> EligibilityReviewOut:
    adv = db.execute(select(Advocate).where(Advocate.id == rev.advocate_id)).scalar_one()
    usr = db.execute(select(User).where(User.id == adv.user_id)).scalar_one()
    return EligibilityReviewOut(
        id=rev.id,
        advocate_id=rev.advocate_id,
        advocate_name=usr.full_name,
        bar_enrollment_number=adv.bar_enrollment_number,
        election_id=rev.election_id,
        jurisdiction_id=rev.jurisdiction_id,
        assigned_officer_id=rev.assigned_officer_id,
        automated_flags=rev.automated_flags or [],
        checklist_state=rev.checklist_state or {},
        previous_status=rev.previous_status,
        final_decision=rev.final_decision,
        decision_reason=rev.decision_reason,
        decided_by_officer_id=rev.decided_by_officer_id,
        decided_at=rev.decided_at,
        review_deadline_at=rev.review_deadline_at,
        is_human_verified=rev.is_human_verified,
        can_auto_reject=False,
    )


@router.get("/reviews", response_model=list[EligibilityReviewOut])
def list_eligibility_reviews(
    jurisdiction_id: uuid.UUID | None = Query(default=None),
    election_id: uuid.UUID | None = Query(default=None),
    ctx: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    enforce_jurisdiction_permission(ctx, db, permission="scrutiny:review", jurisdiction_id=jurisdiction_id)
    stmt = select(EligibilityReview)
    if jurisdiction_id is not None:
        stmt = stmt.where(EligibilityReview.jurisdiction_id == jurisdiction_id)
    elif not ctx.is_global_admin:
        stmt = stmt.where(EligibilityReview.jurisdiction_id.in_(ctx.allowed_jurisdictions))
    if election_id is not None:
        stmt = stmt.where(EligibilityReview.election_id == election_id)

    rows = db.execute(stmt.order_by(EligibilityReview.updated_at.desc())).scalars().all()
    return [_serialize_review(db, r) for r in rows]


@router.post("/reviews/{advocate_id}/run-advisory-check", response_model=EligibilityReviewOut)
def run_advisory_discrepancy_check(
    advocate_id: uuid.UUID,
    election_id: uuid.UUID = Query(...),
    ctx: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    """Run non-binding discrepancy checks for human scrutiny review (never rejects)."""
    adv = db.execute(select(Advocate).where(Advocate.id == advocate_id)).scalar_one_or_none()
    election = db.execute(select(Election).where(Election.id == election_id)).scalar_one_or_none()
    if not adv or not election:
        raise DBESError(status_code=404, code="record_not_found", message_en="Advocate or election not found.")
    if adv.primary_jurisdiction_id != election.jurisdiction_id:
        raise DBESError(
            status_code=400,
            code="jurisdiction_mismatch",
            message_en="Advocate jurisdiction does not match election jurisdiction.",
        )

    enforce_jurisdiction_permission(
        ctx, db, permission="scrutiny:review", jurisdiction_id=adv.primary_jurisdiction_id
    )
    ruleset = db.execute(select(ElectionRuleset).where(ElectionRuleset.id == election.ruleset_id)).scalar_one()
    flags = compute_advisory_flags(db, advocate=adv, ruleset=ruleset)

    rev = db.execute(
        select(EligibilityReview).where(
            EligibilityReview.advocate_id == adv.id,
            EligibilityReview.election_id == election.id,
        )
    ).scalar_one_or_none()

    if not rev:
        rev = EligibilityReview(
            advocate_id=adv.id,
            election_id=election.id,
            jurisdiction_id=adv.primary_jurisdiction_id,
            assigned_officer_id=ctx.user.id,
            automated_flags=flags,
            previous_status=adv.eligibility_status,
            review_deadline_at=datetime.now(timezone.utc) + timedelta(days=3),
            is_human_verified=False,
        )
        db.add(rev)
    else:
        rev.automated_flags = flags
    db.flush()

    record_audit_event(
        db,
        actor_user_id=ctx.user.id,
        actor_role_snapshot=ctx.role_snapshot(),
        jurisdiction_id=adv.primary_jurisdiction_id,
        action="advisory_discrepancy_check_run",
        target_type="eligibility_review",
        target_id=rev.id,
        payload={"flag_count": len(flags), "advisory_only": True},
        ip_address=ctx.ip_address,
        request_id=ctx.request_id,
    )
    db.commit()
    return _serialize_review(db, rev)


@router.post("/reviews/{advocate_id}/decide", response_model=EligibilityReviewOut)
def human_decide_eligibility(
    advocate_id: uuid.UUID,
    body: EligibilityDecisionRequest,
    ctx: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    """Record an authorized human scrutiny decision on advocate verification & eligibility."""
    adv = db.execute(select(Advocate).where(Advocate.id == advocate_id)).scalar_one_or_none()
    election = db.execute(select(Election).where(Election.id == body.election_id)).scalar_one_or_none()
    if not adv or not election:
        raise DBESError(status_code=404, code="record_not_found", message_en="Advocate or election not found.")
    if adv.primary_jurisdiction_id != election.jurisdiction_id:
        raise DBESError(
            status_code=400,
            code="jurisdiction_mismatch",
            message_en="Advocate jurisdiction does not match election jurisdiction.",
        )

    enforce_jurisdiction_permission(
        ctx, db, permission="scrutiny:decide_eligibility", jurisdiction_id=adv.primary_jurisdiction_id
    )

    now = datetime.now(timezone.utc)
    ruleset = db.execute(select(ElectionRuleset).where(ElectionRuleset.id == election.ruleset_id)).scalar_one()
    flags = compute_advisory_flags(db, advocate=adv, ruleset=ruleset)

    rev = db.execute(
        select(EligibilityReview).where(
            EligibilityReview.advocate_id == adv.id,
            EligibilityReview.election_id == election.id,
        )
    ).scalar_one_or_none()

    prev_status = adv.eligibility_status
    clean_reason = sanitize_text(body.decision_reason) or body.decision_reason
    if not rev:
        rev = EligibilityReview(
            advocate_id=adv.id,
            election_id=election.id,
            jurisdiction_id=adv.primary_jurisdiction_id,
            assigned_officer_id=ctx.user.id,
            automated_flags=flags,
            checklist_state=body.checklist_state,
            previous_status=prev_status,
            final_decision=body.eligibility_status,
            decision_reason=clean_reason,
            decided_by_officer_id=ctx.user.id,
            decided_at=now,
            is_human_verified=True,
        )
        db.add(rev)
    else:
        rev.automated_flags = flags
        rev.checklist_state = body.checklist_state
        rev.previous_status = prev_status
        rev.final_decision = body.eligibility_status
        rev.decision_reason = clean_reason
        rev.decided_by_officer_id = ctx.user.id
        rev.decided_at = now
        rev.is_human_verified = True

    adv.verification_status = body.verification_status
    adv.eligibility_status = body.eligibility_status
    adv.status_note = clean_reason
    adv.last_reviewed_by_id = ctx.user.id
    adv.last_reviewed_at = now

    adv_user = db.execute(select(User).where(User.id == adv.user_id)).scalar_one()
    roll_entry = db.execute(
        select(ElectoralRollEntry).where(
            ElectoralRollEntry.election_id == election.id,
            ElectoralRollEntry.advocate_id == adv.id,
        )
    ).scalar_one_or_none()
    if body.eligibility_status == "verified":
        if not roll_entry:
            serial_num = f"{election.code}-R-{str(adv.id)[:6].upper()}"
            roll_entry = ElectoralRollEntry(
                election_id=election.id,
                jurisdiction_id=election.jurisdiction_id,
                advocate_id=adv.id,
                roll_serial_number=serial_num,
                public_display_name=adv_user.full_name,
                masked_enrollment_ref=mask_enrollment_ref(adv.bar_enrollment_number),
                eligibility_state="verified",
                roll_status="approved",
                verified_by_officer_id=ctx.user.id,
                verified_at=now,
                verification_reason=clean_reason,
                is_demo=True,
            )
            db.add(roll_entry)
        else:
            roll_entry.eligibility_state = "verified"
            roll_entry.roll_status = "approved"
            roll_entry.verified_by_officer_id = ctx.user.id
            roll_entry.verified_at = now
            roll_entry.verification_reason = clean_reason
    elif roll_entry and body.eligibility_status == "rejected":
        roll_entry.eligibility_state = "rejected"
        roll_entry.roll_status = "removed_with_reason"
        roll_entry.verification_reason = clean_reason

    db.add(
        Notification(
            user_id=adv.user_id,
            jurisdiction_id=adv.primary_jurisdiction_id,
            category="eligibility",
            title_en=f"Eligibility Status Updated: {body.eligibility_status.replace('_', ' ').title()}",
            title_hi="पात्रता स्थिति अद्यतन की गई",
            body_en=f"Human scrutiny decision by officer: {clean_reason}",
            body_hi=f"संवीक्षा अधिकारी का निर्णय: {clean_reason}",
            related_entity_type="eligibility_review",
            related_entity_id=rev.id,
        )
    )
    db.flush()

    record_audit_event(
        db,
        actor_user_id=ctx.user.id,
        actor_role_snapshot=ctx.role_snapshot(),
        jurisdiction_id=adv.primary_jurisdiction_id,
        action="human_eligibility_decision",
        target_type="advocate",
        target_id=adv.id,
        payload={
            "previous_status": prev_status,
            "new_eligibility_status": body.eligibility_status,
            "new_verification_status": body.verification_status,
            "reason": clean_reason,
            "human_verified": True,
        },
        ip_address=ctx.ip_address,
        request_id=ctx.request_id,
    )
    db.commit()
    return _serialize_review(db, rev)
