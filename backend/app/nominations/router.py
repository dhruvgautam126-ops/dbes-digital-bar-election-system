"""Nomination filing with proposer/seconder enrollment verification and scrutiny."""

from datetime import datetime, timezone
from typing import Literal
import uuid

from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.advocates.models import Advocate
from app.auth.models import User
from app.candidates.models import Candidate
from app.core.audit_chain import record_audit_event
from app.core.exceptions import DBESError
from app.core.rbac import AuthContext, enforce_jurisdiction_permission, get_current_context
from app.core.security import sanitize_text
from app.database import get_db
from app.elections.models import Election
from app.nominations.models import Nomination
from app.notifications.models import Notification

router = APIRouter(prefix="/nominations", tags=["Nominations & Scrutiny"])


class NominationSubmitRequest(BaseModel):
    election_id: uuid.UUID
    post_code: str = Field(min_length=2, max_length=48)
    post_title_en: str = Field(min_length=3, max_length=140)
    post_title_hi: str = Field(min_length=3, max_length=140)
    proposer_advocate_ref: str = Field(min_length=4, max_length=64)
    seconder_advocate_ref: str = Field(min_length=4, max_length=64)
    manifesto_summary_en: str = Field(min_length=10, max_length=2000)
    manifesto_summary_hi: str = Field(min_length=10, max_length=2000)


class NominationScrutinyRequest(BaseModel):
    scrutiny_status: Literal["under_review", "accepted", "rejected", "withdrawn"]
    scrutiny_reason: str = Field(min_length=8, max_length=2000)
    ballot_serial_demo: int | None = Field(default=None, ge=1, le=999)


@router.get("/")
def list_nominations(
    jurisdiction_id: uuid.UUID | None = Query(default=None),
    election_id: uuid.UUID | None = Query(default=None),
    ctx: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    stmt = select(Nomination)
    if ctx.role_codes == {"advocate"}:
        adv = db.execute(select(Advocate).where(Advocate.user_id == ctx.user.id)).scalar_one_or_none()
        if not adv:
            return []
        stmt = stmt.where(Nomination.advocate_id == adv.id)
    else:
        enforce_jurisdiction_permission(ctx, db, permission="scrutiny:review", jurisdiction_id=jurisdiction_id)
        if jurisdiction_id is not None:
            stmt = stmt.where(Nomination.jurisdiction_id == jurisdiction_id)
        elif not ctx.is_global_admin:
            stmt = stmt.where(Nomination.jurisdiction_id.in_(ctx.allowed_jurisdictions))

    if election_id is not None:
        stmt = stmt.where(Nomination.election_id == election_id)

    rows = db.execute(stmt.order_by(Nomination.submitted_at.desc())).scalars().all()
    results = []
    for n in rows:
        adv = db.execute(select(Advocate).where(Advocate.id == n.advocate_id)).scalar_one()
        usr = db.execute(select(User).where(User.id == adv.user_id)).scalar_one()
        results.append(
            {
                "id": n.id,
                "election_id": n.election_id,
                "jurisdiction_id": n.jurisdiction_id,
                "advocate_id": n.advocate_id,
                "advocate_name": usr.full_name,
                "bar_enrollment_number": adv.bar_enrollment_number,
                "candidate_id": n.candidate_id,
                "post_code": n.post_code,
                "post_title_en": n.post_title_en,
                "post_title_hi": n.post_title_hi,
                "proposer_advocate_ref": n.proposer_advocate_ref,
                "seconder_advocate_ref": n.seconder_advocate_ref,
                "scrutiny_status": n.scrutiny_status,
                "scrutiny_reason": n.scrutiny_reason,
                "scrutinized_at": n.scrutinized_at,
                "submitted_at": n.submitted_at,
            }
        )
    return results


@router.post("/", status_code=status.HTTP_201_CREATED)
def submit_nomination(
    body: NominationSubmitRequest,
    ctx: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    adv = db.execute(select(Advocate).where(Advocate.user_id == ctx.user.id)).scalar_one_or_none()
    if not adv:
        raise DBESError(status_code=404, code="advocate_not_found", message_en="Advocate profile not found.")
    election = db.execute(select(Election).where(Election.id == body.election_id)).scalar_one_or_none()
    if not election:
        raise DBESError(status_code=404, code="election_not_found", message_en="Election not found.")
    if adv.primary_jurisdiction_id != election.jurisdiction_id:
        raise DBESError(
            status_code=403,
            code="cross_jurisdiction_denied",
            message_en="Advocate cannot file nomination in a different jurisdiction.",
        )
    if adv.eligibility_status != "verified":
        raise DBESError(
            status_code=400,
            code="eligibility_not_verified",
            message_en="Only verified advocates may submit a candidate nomination.",
        )

    proposer_ref = body.proposer_advocate_ref.strip()
    seconder_ref = body.seconder_advocate_ref.strip()
    if proposer_ref == adv.bar_enrollment_number or seconder_ref == adv.bar_enrollment_number or proposer_ref == seconder_ref:
        raise DBESError(
            status_code=422,
            code="invalid_proposer_seconder",
            message_en="Candidate, proposer, and seconder must be three distinct advocates.",
        )

    proposer = db.execute(
        select(Advocate).where(
            Advocate.bar_enrollment_number == proposer_ref,
            Advocate.primary_jurisdiction_id == election.jurisdiction_id,
        )
    ).scalar_one_or_none()
    seconder = db.execute(
        select(Advocate).where(
            Advocate.bar_enrollment_number == seconder_ref,
            Advocate.primary_jurisdiction_id == election.jurisdiction_id,
        )
    ).scalar_one_or_none()

    if not proposer or not seconder:
        raise DBESError(
            status_code=422,
            code="invalid_advocate_reference",
            message_en="Proposer or seconder bar enrollment reference was not found in this jurisdiction.",
            message_hi="प्रस्तावक या समर्थक बार नामांकन संदर्भ इस क्षेत्राधिकार में नहीं मिला।",
        )

    cand = Candidate(
        election_id=election.id,
        jurisdiction_id=election.jurisdiction_id,
        advocate_id=adv.id,
        post_code=body.post_code.strip().upper(),
        post_title_en=sanitize_text(body.post_title_en) or body.post_title_en,
        post_title_hi=sanitize_text(body.post_title_hi) or body.post_title_hi,
        display_name_en=ctx.user.full_name,
        display_name_hi=ctx.user.full_name_hi or ctx.user.full_name,
        manifesto_summary_en=sanitize_text(body.manifesto_summary_en) or body.manifesto_summary_en,
        manifesto_summary_hi=sanitize_text(body.manifesto_summary_hi) or body.manifesto_summary_hi,
        public_profile_approved=False,
        status="nominated",
        is_demo=True,
    )
    db.add(cand)
    db.flush()

    nom = Nomination(
        election_id=election.id,
        jurisdiction_id=election.jurisdiction_id,
        advocate_id=adv.id,
        candidate_id=cand.id,
        post_code=cand.post_code,
        post_title_en=cand.post_title_en,
        post_title_hi=cand.post_title_hi,
        proposer_advocate_ref=proposer_ref,
        seconder_advocate_ref=seconder_ref,
        scrutiny_status="submitted",
    )
    db.add(nom)
    db.flush()

    record_audit_event(
        db,
        actor_user_id=ctx.user.id,
        actor_role_snapshot=ctx.role_snapshot(),
        jurisdiction_id=election.jurisdiction_id,
        action="nomination_submitted",
        target_type="nomination",
        target_id=nom.id,
        payload={"post_code": nom.post_code, "proposer": proposer_ref, "seconder": seconder_ref},
        ip_address=ctx.ip_address,
        request_id=ctx.request_id,
    )
    db.commit()
    return {"id": nom.id, "candidate_id": cand.id, "scrutiny_status": nom.scrutiny_status}


@router.post("/{nomination_id}/scrutiny")
def scrutinize_nomination(
    nomination_id: uuid.UUID,
    body: NominationScrutinyRequest,
    ctx: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    nom = db.execute(select(Nomination).where(Nomination.id == nomination_id)).scalar_one_or_none()
    if not nom:
        raise DBESError(status_code=404, code="nomination_not_found", message_en="Nomination not found.")
    enforce_jurisdiction_permission(
        ctx, db, permission="scrutiny:review", jurisdiction_id=nom.jurisdiction_id
    )

    now = datetime.now(timezone.utc)
    clean_reason = sanitize_text(body.scrutiny_reason) or body.scrutiny_reason
    nom.scrutiny_status = body.scrutiny_status
    nom.scrutiny_officer_id = ctx.user.id
    nom.scrutiny_reason = clean_reason
    nom.scrutinized_at = now

    if nom.candidate_id:
        cand = db.execute(select(Candidate).where(Candidate.id == nom.candidate_id)).scalar_one_or_none()
        if cand:
            if body.scrutiny_status == "accepted":
                cand.status = "approved"
                cand.public_profile_approved = True
                if body.ballot_serial_demo:
                    cand.ballot_serial_demo = body.ballot_serial_demo
            elif body.scrutiny_status == "rejected":
                cand.status = "rejected"
                cand.public_profile_approved = False
            elif body.scrutiny_status == "withdrawn":
                cand.status = "withdrawn"
                cand.public_profile_approved = False
            else:
                cand.status = "under_scrutiny"

    adv = db.execute(select(Advocate).where(Advocate.id == nom.advocate_id)).scalar_one()
    db.add(
        Notification(
            user_id=adv.user_id,
            jurisdiction_id=nom.jurisdiction_id,
            category="notice",
            title_en=f"Nomination Scrutiny Update: {body.scrutiny_status.title()}",
            title_hi="नामांकन संवीक्षा स्थिति अद्यतन",
            body_en=f"Post {nom.post_title_en}: {clean_reason}",
            body_hi=f"पद {nom.post_title_hi}: {clean_reason}",
            related_entity_type="nomination",
            related_entity_id=nom.id,
        )
    )
    record_audit_event(
        db,
        actor_user_id=ctx.user.id,
        actor_role_snapshot=ctx.role_snapshot(),
        jurisdiction_id=nom.jurisdiction_id,
        action="nomination_scrutinized",
        target_type="nomination",
        target_id=nom.id,
        payload={"status": body.scrutiny_status, "reason": clean_reason},
        ip_address=ctx.ip_address,
        request_id=ctx.request_id,
    )
    db.commit()
    return {"id": nom.id, "scrutiny_status": nom.scrutiny_status, "scrutiny_reason": nom.scrutiny_reason}
