"""Append-only hash-chained audit event viewer, integrity verification, and security monitor."""

from datetime import datetime, timezone
import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.audit.models import AuditEvent, SecurityEvent
from app.core.audit_chain import record_audit_event, verify_audit_chain
from app.core.exceptions import DBESError
from app.core.pagination import PageParams, build_paginated_response
from app.core.rbac import AuthContext, enforce_jurisdiction_permission, get_current_context
from app.database import get_db

router = APIRouter(prefix="/audit", tags=["Audit Trail & Security Events"])


@router.get("/events")
def list_audit_events(
    jurisdiction_id: uuid.UUID | None = Query(default=None),
    action: str | None = Query(default=None, max_length=96),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    ctx: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    enforce_jurisdiction_permission(ctx, db, permission="audit:read", jurisdiction_id=jurisdiction_id)
    params = PageParams(page=page, page_size=page_size)
    stmt = select(AuditEvent)
    if jurisdiction_id is not None:
        stmt = stmt.where(AuditEvent.jurisdiction_id == jurisdiction_id)
    elif not ctx.is_global_admin:
        stmt = stmt.where(
            (AuditEvent.jurisdiction_id.in_(ctx.allowed_jurisdictions))
            | (AuditEvent.actor_user_id == ctx.user.id)
        )
    if action:
        stmt = stmt.where(AuditEvent.action.ilike(f"%{action.strip()}%"))

    total = db.execute(select(func.count()).select_from(stmt.subquery())).scalar_one()
    rows = db.execute(
        stmt.order_by(AuditEvent.sequence_no.desc()).offset(params.offset).limit(params.page_size)
    ).scalars().all()
    items = [
        {
            "id": e.id,
            "sequence_no": e.sequence_no,
            "actor_user_id": e.actor_user_id,
            "actor_role_snapshot": e.actor_role_snapshot,
            "jurisdiction_id": e.jurisdiction_id,
            "action": e.action,
            "target_type": e.target_type,
            "target_id": e.target_id,
            "ip_address": e.ip_address,
            "request_id": e.request_id,
            "payload_json": e.payload_json,
            "prev_hash": e.prev_hash,
            "event_hash": e.event_hash,
            "created_at": e.created_at,
        }
        for e in rows
    ]
    return build_paginated_response(items, total, params)


@router.get("/verify-chain")
def verify_audit_log_chain(
    ctx: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    enforce_jurisdiction_permission(ctx, db, permission="audit:read", jurisdiction_id=None)
    return verify_audit_chain(db)


@router.get("/security-events")
def list_security_events(
    jurisdiction_id: uuid.UUID | None = Query(default=None),
    severity: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    ctx: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    enforce_jurisdiction_permission(ctx, db, permission="audit:read", jurisdiction_id=jurisdiction_id)
    params = PageParams(page=page, page_size=page_size)
    stmt = select(SecurityEvent)
    if jurisdiction_id is not None:
        stmt = stmt.where(SecurityEvent.jurisdiction_id == jurisdiction_id)
    elif not ctx.is_global_admin:
        stmt = stmt.where(
            (SecurityEvent.jurisdiction_id.in_(ctx.allowed_jurisdictions))
            | (SecurityEvent.jurisdiction_id.is_(None))
        )
    if severity:
        stmt = stmt.where(SecurityEvent.severity == severity)

    total = db.execute(select(func.count()).select_from(stmt.subquery())).scalar_one()
    rows = db.execute(
        stmt.order_by(SecurityEvent.created_at.desc()).offset(params.offset).limit(params.page_size)
    ).scalars().all()
    items = [
        {
            "id": s.id,
            "event_type": s.event_type,
            "severity": s.severity,
            "user_id": s.user_id,
            "jurisdiction_id": s.jurisdiction_id,
            "ip_address": s.ip_address,
            "details": s.details,
            "resolved": s.resolved,
            "resolved_at": s.resolved_at,
            "created_at": s.created_at,
        }
        for s in rows
    ]
    return build_paginated_response(items, total, params)


@router.post("/security-events/{event_id}/resolve")
def resolve_security_event(
    event_id: uuid.UUID,
    ctx: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    ev = db.execute(select(SecurityEvent).where(SecurityEvent.id == event_id)).scalar_one_or_none()
    if not ev:
        raise DBESError(status_code=404, code="security_event_not_found", message_en="Security event not found.")
    enforce_jurisdiction_permission(
        ctx, db, permission="admin:security_manage", jurisdiction_id=ev.jurisdiction_id
    )
    ev.resolved = True
    ev.resolved_by = ctx.user.id
    ev.resolved_at = datetime.now(timezone.utc)
    record_audit_event(
        db,
        actor_user_id=ctx.user.id,
        actor_role_snapshot=ctx.role_snapshot(),
        jurisdiction_id=ev.jurisdiction_id,
        action="security_event_resolved",
        target_type="security_event",
        target_id=ev.id,
        payload={"event_type": ev.event_type},
        ip_address=ctx.ip_address,
        request_id=ctx.request_id,
    )
    db.commit()
    return {"id": ev.id, "resolved": True}
