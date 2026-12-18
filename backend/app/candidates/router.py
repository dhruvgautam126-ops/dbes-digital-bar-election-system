"""Candidate profiles listing & approved directory management."""

import uuid

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.candidates.models import Candidate
from app.core.audit_chain import record_audit_event
from app.core.exceptions import DBESError
from app.core.rbac import AuthContext, enforce_jurisdiction_permission, get_current_context
from app.core.security import sanitize_text
from app.database import get_db

router = APIRouter(prefix="/candidates", tags=["Candidates"])


class CandidateProfilePatch(BaseModel):
    manifesto_summary_en: str | None = Field(default=None, max_length=2500)
    manifesto_summary_hi: str | None = Field(default=None, max_length=2500)
    ballot_serial_demo: int | None = Field(default=None, ge=1, le=999)
    public_profile_approved: bool | None = None


@router.get("/")
def list_candidates(
    election_id: uuid.UUID | None = Query(default=None),
    jurisdiction_id: uuid.UUID | None = Query(default=None),
    ctx: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    stmt = select(Candidate)
    if election_id is not None:
        stmt = stmt.where(Candidate.election_id == election_id)
    if jurisdiction_id is not None:
        stmt = stmt.where(Candidate.jurisdiction_id == jurisdiction_id)
    elif not ctx.is_global_admin and ctx.allowed_jurisdictions:
        stmt = stmt.where(Candidate.jurisdiction_id.in_(ctx.allowed_jurisdictions))

    rows = db.execute(stmt.order_by(Candidate.post_code.asc(), Candidate.ballot_serial_demo.asc())).scalars().all()
    return [
        {
            "id": c.id,
            "election_id": c.election_id,
            "jurisdiction_id": c.jurisdiction_id,
            "advocate_id": c.advocate_id,
            "post_code": c.post_code,
            "post_title_en": c.post_title_en,
            "post_title_hi": c.post_title_hi,
            "display_name_en": c.display_name_en,
            "display_name_hi": c.display_name_hi,
            "ballot_serial_demo": c.ballot_serial_demo,
            "manifesto_summary_en": c.manifesto_summary_en,
            "manifesto_summary_hi": c.manifesto_summary_hi,
            "public_profile_approved": c.public_profile_approved,
            "status": c.status,
            "is_demo": c.is_demo,
        }
        for c in rows
    ]


@router.patch("/{candidate_id}")
def update_candidate_profile(
    candidate_id: uuid.UUID,
    body: CandidateProfilePatch,
    ctx: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    cand = db.execute(select(Candidate).where(Candidate.id == candidate_id)).scalar_one_or_none()
    if not cand:
        raise DBESError(status_code=404, code="candidate_not_found", message_en="Candidate not found.")
    enforce_jurisdiction_permission(
        ctx, db, permission="scrutiny:review", jurisdiction_id=cand.jurisdiction_id
    )
    if body.manifesto_summary_en is not None:
        cand.manifesto_summary_en = sanitize_text(body.manifesto_summary_en) or cand.manifesto_summary_en
    if body.manifesto_summary_hi is not None:
        cand.manifesto_summary_hi = sanitize_text(body.manifesto_summary_hi) or cand.manifesto_summary_hi
    if body.ballot_serial_demo is not None:
        cand.ballot_serial_demo = body.ballot_serial_demo
    if body.public_profile_approved is not None:
        cand.public_profile_approved = body.public_profile_approved

    record_audit_event(
        db,
        actor_user_id=ctx.user.id,
        actor_role_snapshot=ctx.role_snapshot(),
        jurisdiction_id=cand.jurisdiction_id,
        action="candidate_profile_updated",
        target_type="candidate",
        target_id=cand.id,
        payload={"public_profile_approved": cand.public_profile_approved},
        ip_address=ctx.ip_address,
        request_id=ctx.request_id,
    )
    db.commit()
    return {"id": cand.id, "public_profile_approved": cand.public_profile_approved, "status": cand.status}
