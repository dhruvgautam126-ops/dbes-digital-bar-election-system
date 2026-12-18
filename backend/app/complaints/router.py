"""Confidential complaint submission, tracking, and restricted administrative oversight."""

from datetime import datetime, timezone
from typing import Literal
import uuid

from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.complaints.models import Complaint
from app.core.audit_chain import record_audit_event
from app.core.exceptions import DBESError
from app.core.rbac import AuthContext, enforce_jurisdiction_permission, get_current_context
from app.core.security import sanitize_text
from app.database import get_db
from app.jurisdictions.models import Jurisdiction
from app.notifications.models import Notification

router = APIRouter(prefix="/complaints", tags=["Complaints & Grievance Redressal"])


class ComplaintCreateRequest(BaseModel):
    jurisdiction_id: uuid.UUID
    election_id: uuid.UUID | None = None
    category: Literal[
        "roll_error",
        "nomination_dispute",
        "conduct_concern",
        "accessibility_issue",
        "technical_issue",
    ]
    title: str = Field(min_length=5, max_length=200)
    description: str = Field(min_length=10, max_length=4000)
    is_confidential: bool = True


class ComplaintTriageRequest(BaseModel):
    status: Literal["submitted", "triage", "investigating", "resolved", "dismissed"]
    assigned_officer_id: uuid.UUID | None = None
    internal_notes_restricted: str | None = Field(default=None, max_length=3000)
    resolution_note: str | None = Field(default=None, max_length=3000)


@router.get("/")
def list_complaints(
    jurisdiction_id: uuid.UUID | None = Query(default=None),
    tracking_code: str | None = Query(default=None),
    ctx: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    has_any_oversight = ctx.has_permission("complaints:oversight", jurisdiction_id=None)
    stmt = select(Complaint)
    if not has_any_oversight:
        stmt = stmt.where(Complaint.complainant_user_id == ctx.user.id)
    else:
        enforce_jurisdiction_permission(
            ctx, db, permission="complaints:oversight", jurisdiction_id=jurisdiction_id
        )
        if jurisdiction_id is not None:
            stmt = stmt.where(Complaint.jurisdiction_id == jurisdiction_id)
        elif not ctx.is_global_admin:
            stmt = stmt.where(Complaint.jurisdiction_id.in_(ctx.allowed_jurisdictions))

    if tracking_code:
        stmt = stmt.where(Complaint.tracking_code == tracking_code.strip().upper())

    rows = db.execute(stmt.order_by(Complaint.created_at.desc())).scalars().all()
    return [
        {
            "id": c.id,
            "tracking_code": c.tracking_code,
            "jurisdiction_id": c.jurisdiction_id,
            "election_id": c.election_id,
            "category": c.category,
            "is_confidential": c.is_confidential,
            "title": c.title,
            "description": c.description,
            "status": c.status,
            "assigned_officer_id": c.assigned_officer_id,
            "internal_notes_restricted": c.internal_notes_restricted if has_any_oversight else None,
            "resolution_note": c.resolution_note,
            "resolved_at": c.resolved_at,
            "created_at": c.created_at,
            "updated_at": c.updated_at,
        }
        for c in rows
    ]


@router.post("/", status_code=status.HTTP_201_CREATED)
def submit_complaint(
    body: ComplaintCreateRequest,
    ctx: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    jur = db.execute(select(Jurisdiction).where(Jurisdiction.id == body.jurisdiction_id)).scalar_one_or_none()
    if not jur:
        raise DBESError(status_code=404, code="jurisdiction_not_found", message_en="Jurisdiction not found.")

    tracking_code = f"CMP-{jur.code}-{uuid.uuid4().hex[:6].upper()}"
    comp = Complaint(
        tracking_code=tracking_code,
        jurisdiction_id=jur.id,
        election_id=body.election_id,
        complainant_user_id=ctx.user.id,
        category=body.category,
        is_confidential=body.is_confidential,
        title=sanitize_text(body.title) or body.title,
        description=sanitize_text(body.description) or body.description,
        status="submitted",
    )
    db.add(comp)
    db.flush()

    db.add(
        Notification(
            user_id=ctx.user.id,
            jurisdiction_id=jur.id,
            category="complaint",
            title_en=f"Complaint Registered ({tracking_code})",
            title_hi=f"शिकायत दर्ज ({tracking_code})",
            body_en=f"Your complaint '{comp.title}' has been submitted confidentially under {jur.code}.",
            body_hi=f"आपकी शिकायत '{comp.title}' गोपनीय रूप से दर्ज की गई है।",
            related_entity_type="complaint",
            related_entity_id=comp.id,
        )
    )
    record_audit_event(
        db,
        actor_user_id=ctx.user.id,
        actor_role_snapshot=ctx.role_snapshot(),
        jurisdiction_id=jur.id,
        action="complaint_submitted",
        target_type="complaint",
        target_id=comp.id,
        payload={"tracking_code": tracking_code, "category": body.category},
        ip_address=ctx.ip_address,
        request_id=ctx.request_id,
    )
    db.commit()
    return {"id": comp.id, "tracking_code": comp.tracking_code, "status": comp.status}


@router.patch("/{complaint_id}/triage")
def triage_complaint(
    complaint_id: uuid.UUID,
    body: ComplaintTriageRequest,
    ctx: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    comp = db.execute(select(Complaint).where(Complaint.id == complaint_id)).scalar_one_or_none()
    if not comp:
        raise DBESError(status_code=404, code="complaint_not_found", message_en="Complaint not found.")
    enforce_jurisdiction_permission(
        ctx, db, permission="complaints:oversight", jurisdiction_id=comp.jurisdiction_id
    )

    comp.status = body.status
    if body.assigned_officer_id is not None:
        comp.assigned_officer_id = body.assigned_officer_id
    if body.internal_notes_restricted is not None:
        comp.internal_notes_restricted = sanitize_text(body.internal_notes_restricted)
    if body.resolution_note is not None:
        comp.resolution_note = sanitize_text(body.resolution_note)
    if body.status in ("resolved", "dismissed"):
        comp.resolved_at = datetime.now(timezone.utc)

    db.add(
        Notification(
            user_id=comp.complainant_user_id,
            jurisdiction_id=comp.jurisdiction_id,
            category="complaint",
            title_en=f"Complaint {comp.tracking_code}: {body.status.title()}",
            title_hi=f"शिकायत {comp.tracking_code} स्थिति अद्यतन",
            body_en=comp.resolution_note or f"Complaint moved to {body.status}.",
            body_hi=comp.resolution_note or f"शिकायत की स्थिति अब {body.status} है।",
            related_entity_type="complaint",
            related_entity_id=comp.id,
        )
    )
    record_audit_event(
        db,
        actor_user_id=ctx.user.id,
        actor_role_snapshot=ctx.role_snapshot(),
        jurisdiction_id=comp.jurisdiction_id,
        action="complaint_triaged",
        target_type="complaint",
        target_id=comp.id,
        payload={"tracking_code": comp.tracking_code, "status": comp.status},
        ip_address=ctx.ip_address,
        request_id=ctx.request_id,
    )
    db.commit()
    return {"id": comp.id, "tracking_code": comp.tracking_code, "status": comp.status}
