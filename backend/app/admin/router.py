"""Administrative oversight: dual-control corrections, system health, backups, settings."""

from datetime import datetime, timezone
from typing import Literal
import uuid

from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.admin.models import BackupRecord, CorrectionRequest, SystemSetting
from app.advocates.models import Advocate
from app.audit.models import AuditEvent, SecurityEvent
from app.complaints.models import Complaint
from app.core.audit_chain import record_audit_event, verify_audit_chain
from app.core.exceptions import DBESError
from app.core.rbac import AuthContext, enforce_jurisdiction_permission, get_current_context
from app.core.security import sanitize_text
from app.database import check_database_health, get_db
from app.elections.models import Election, ElectoralRollEntry
from app.scrutiny.models import Objection

router = APIRouter(prefix="/admin", tags=["Administration, Corrections & Health"])


class CorrectionSubmitRequest(BaseModel):
    jurisdiction_id: uuid.UUID
    target_table: Literal["electoral_roll_entries", "advocates"]
    target_id: uuid.UUID
    field_name: Literal["public_display_name", "roll_status", "practice_city", "status_note"]
    previous_value: dict
    corrected_value: dict
    reason: str = Field(min_length=8, max_length=2000)
    evidence_reference: str = Field(min_length=4, max_length=240)


class CorrectionDecisionRequest(BaseModel):
    decision: Literal["approved", "rejected"]
    approval_comment: str = Field(min_length=5, max_length=1000)


class BackupRecordCreate(BaseModel):
    backup_label: str = Field(min_length=4, max_length=120)
    storage_location: str = Field(min_length=4, max_length=255)
    checksum_sha256: str = Field(min_length=64, max_length=64)
    size_bytes: int = Field(ge=1)
    status: Literal["completed", "verified", "failed"] = "verified"


class SettingUpsertRequest(BaseModel):
    jurisdiction_id: uuid.UUID | None = None
    setting_value: dict
    description: str = Field(min_length=4, max_length=500)


@router.get("/corrections")
def list_correction_requests(
    jurisdiction_id: uuid.UUID | None = Query(default=None),
    ctx: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    enforce_jurisdiction_permission(
        ctx, db, permission="admin:corrections", jurisdiction_id=jurisdiction_id
    )
    stmt = select(CorrectionRequest)
    if jurisdiction_id is not None:
        stmt = stmt.where(CorrectionRequest.jurisdiction_id == jurisdiction_id)
    elif not ctx.is_global_admin:
        stmt = stmt.where(CorrectionRequest.jurisdiction_id.in_(ctx.allowed_jurisdictions))
    rows = db.execute(stmt.order_by(CorrectionRequest.requested_at.desc())).scalars().all()
    return [
        {
            "id": c.id,
            "jurisdiction_id": c.jurisdiction_id,
            "target_table": c.target_table,
            "target_id": c.target_id,
            "field_name": c.field_name,
            "previous_value": c.previous_value,
            "corrected_value": c.corrected_value,
            "reason": c.reason,
            "evidence_reference": c.evidence_reference,
            "requesting_officer_id": c.requesting_officer_id,
            "approving_officer_id": c.approving_officer_id,
            "status": c.status,
            "approval_comment": c.approval_comment,
            "audit_event_id": c.audit_event_id,
            "requested_at": c.requested_at,
            "decided_at": c.decided_at,
        }
        for c in rows
    ]


@router.post("/corrections", status_code=status.HTTP_201_CREATED)
def submit_correction_request(
    body: CorrectionSubmitRequest,
    ctx: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    """Create a non-destructive correction request; historical record stays untouched until dual-approved."""
    enforce_jurisdiction_permission(
        ctx, db, permission="admin:corrections", jurisdiction_id=body.jurisdiction_id
    )
    corr = CorrectionRequest(
        jurisdiction_id=body.jurisdiction_id,
        target_table=body.target_table,
        target_id=body.target_id,
        field_name=body.field_name,
        previous_value=body.previous_value,
        corrected_value=body.corrected_value,
        reason=sanitize_text(body.reason) or body.reason,
        evidence_reference=sanitize_text(body.evidence_reference) or body.evidence_reference,
        requesting_officer_id=ctx.user.id,
        status="pending",
    )
    db.add(corr)
    db.flush()

    ev = record_audit_event(
        db,
        actor_user_id=ctx.user.id,
        actor_role_snapshot=ctx.role_snapshot(),
        jurisdiction_id=body.jurisdiction_id,
        action="correction_requested",
        target_type="correction_request",
        target_id=corr.id,
        payload={
            "target_table": body.target_table,
            "target_id": str(body.target_id),
            "field_name": body.field_name,
            "previous_value": body.previous_value,
            "corrected_value": body.corrected_value,
            "reason": corr.reason,
            "evidence_reference": corr.evidence_reference,
        },
        ip_address=ctx.ip_address,
        request_id=ctx.request_id,
    )
    corr.audit_event_id = ev.id
    db.commit()
    return {"id": corr.id, "status": corr.status, "audit_event_id": corr.audit_event_id}


@router.post("/corrections/{correction_id}/decide")
def decide_correction_request(
    correction_id: uuid.UUID,
    body: CorrectionDecisionRequest,
    ctx: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    """Approve or reject a correction request with mandatory separation of duties."""
    corr = db.execute(select(CorrectionRequest).where(CorrectionRequest.id == correction_id)).scalar_one_or_none()
    if not corr:
        raise DBESError(status_code=404, code="correction_not_found", message_en="Correction request not found.")
    enforce_jurisdiction_permission(
        ctx, db, permission="admin:approve_correction", jurisdiction_id=corr.jurisdiction_id
    )
    if corr.requesting_officer_id == ctx.user.id:
        raise DBESError(
            status_code=403,
            code="separation_of_duties_violation",
            message_en="Approving officer cannot be the same officer who requested the correction.",
            message_hi="सुधार अनुरोध करने वाला अधिकारी स्वयं स्वीकृति नहीं दे सकता।",
        )
    if corr.status != "pending":
        raise DBESError(status_code=400, code="correction_already_decided", message_en="Already decided.")

    now = datetime.now(timezone.utc)
    corr.approving_officer_id = ctx.user.id
    corr.status = body.decision
    corr.approval_comment = sanitize_text(body.approval_comment)
    corr.decided_at = now

    if body.decision == "approved":
        new_val = corr.corrected_value.get("value")
        if corr.target_table == "electoral_roll_entries":
            row = db.execute(
                select(ElectoralRollEntry).where(
                    ElectoralRollEntry.id == corr.target_id,
                    ElectoralRollEntry.jurisdiction_id == corr.jurisdiction_id,
                )
            ).scalar_one_or_none()
            if row and corr.field_name in ("public_display_name", "roll_status"):
                setattr(row, corr.field_name, new_val)
        elif corr.target_table == "advocates":
            row = db.execute(
                select(Advocate).where(
                    Advocate.id == corr.target_id,
                    Advocate.primary_jurisdiction_id == corr.jurisdiction_id,
                )
            ).scalar_one_or_none()
            if row and corr.field_name in ("practice_city", "status_note"):
                setattr(row, corr.field_name, new_val)

    ev = record_audit_event(
        db,
        actor_user_id=ctx.user.id,
        actor_role_snapshot=ctx.role_snapshot(),
        jurisdiction_id=corr.jurisdiction_id,
        action=f"correction_{body.decision}",
        target_type="correction_request",
        target_id=corr.id,
        payload={
            "requesting_officer_id": str(corr.requesting_officer_id),
            "approving_officer_id": str(ctx.user.id),
            "previous_value": corr.previous_value,
            "corrected_value": corr.corrected_value,
            "reason": corr.reason,
            "evidence_reference": corr.evidence_reference,
        },
        ip_address=ctx.ip_address,
        request_id=ctx.request_id,
    )
    corr.audit_event_id = ev.id
    db.commit()
    return {
        "id": corr.id,
        "status": corr.status,
        "previous_value": corr.previous_value,
        "corrected_value": corr.corrected_value,
        "audit_event_id": corr.audit_event_id,
    }


@router.get("/system-health")
def get_system_health(
    ctx: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    enforce_jurisdiction_permission(ctx, db, permission="audit:read", jurisdiction_id=None)
    db_ok, db_msg = check_database_health()
    chain = verify_audit_chain(db)
    latest_backup = db.execute(select(BackupRecord).order_by(BackupRecord.created_at.desc()).limit(1)).scalar_one_or_none()
    return {
        "database_ok": db_ok,
        "database_status": db_msg,
        "audit_chain": chain,
        "counts": {
            "elections": db.execute(select(func.count(Election.id))).scalar_one(),
            "advocates": db.execute(select(func.count(Advocate.id))).scalar_one(),
            "complaints_open": db.execute(
                select(func.count(Complaint.id)).where(Complaint.status.in_(["submitted", "triage", "investigating"]))
            ).scalar_one(),
            "security_events_unresolved": db.execute(
                select(func.count(SecurityEvent.id)).where(SecurityEvent.resolved.is_(False))
            ).scalar_one(),
            "audit_events": db.execute(select(func.count(AuditEvent.id))).scalar_one(),
        },
        "latest_backup": {
            "backup_label": latest_backup.backup_label,
            "status": latest_backup.status,
            "checksum_sha256": latest_backup.checksum_sha256,
            "created_at": latest_backup.created_at,
        }
        if latest_backup
        else None,
        "demo_mode": True,
        "live_voting_enabled": False,
    }


@router.get("/backups")
def list_backups(
    ctx: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    enforce_jurisdiction_permission(ctx, db, permission="audit:read", jurisdiction_id=None)
    rows = db.execute(select(BackupRecord).order_by(BackupRecord.created_at.desc())).scalars().all()
    return [
        {
            "id": b.id,
            "backup_label": b.backup_label,
            "storage_location": b.storage_location,
            "checksum_sha256": b.checksum_sha256,
            "size_bytes": b.size_bytes,
            "status": b.status,
            "verified_at": b.verified_at,
            "created_at": b.created_at,
        }
        for b in rows
    ]


@router.post("/backups/record", status_code=status.HTTP_201_CREATED)
def record_backup_verification(
    body: BackupRecordCreate,
    ctx: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    enforce_jurisdiction_permission(ctx, db, permission="admin:security_manage", jurisdiction_id=None)
    rec = BackupRecord(
        backup_label=sanitize_text(body.backup_label) or body.backup_label,
        storage_location=sanitize_text(body.storage_location) or body.storage_location,
        checksum_sha256=body.checksum_sha256.lower(),
        size_bytes=body.size_bytes,
        status=body.status,
        triggered_by=ctx.user.id,
        verified_at=datetime.now(timezone.utc) if body.status == "verified" else None,
    )
    db.add(rec)
    db.flush()
    record_audit_event(
        db,
        actor_user_id=ctx.user.id,
        actor_role_snapshot=ctx.role_snapshot(),
        jurisdiction_id=None,
        action="backup_recorded",
        target_type="backup_record",
        target_id=rec.id,
        payload={"label": rec.backup_label, "status": rec.status},
        ip_address=ctx.ip_address,
        request_id=ctx.request_id,
    )
    db.commit()
    return {"id": rec.id, "backup_label": rec.backup_label, "status": rec.status}


@router.get("/settings")
def list_settings(
    ctx: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    enforce_jurisdiction_permission(ctx, db, permission="audit:read", jurisdiction_id=None)
    rows = db.execute(select(SystemSetting).order_by(SystemSetting.setting_key.asc())).scalars().all()
    return [
        {
            "id": s.id,
            "setting_key": s.setting_key,
            "jurisdiction_id": s.jurisdiction_id,
            "setting_value": s.setting_value,
            "description": s.description,
            "updated_at": s.updated_at,
        }
        for s in rows
    ]


@router.put("/settings/{setting_key}")
def upsert_setting(
    setting_key: str,
    body: SettingUpsertRequest,
    ctx: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    enforce_jurisdiction_permission(
        ctx, db, permission="admin:security_manage", jurisdiction_id=body.jurisdiction_id
    )
    existing = db.execute(
        select(SystemSetting).where(SystemSetting.setting_key == setting_key)
    ).scalar_one_or_none()
    if existing:
        existing.setting_value = body.setting_value
        existing.description = body.description
        existing.updated_by = ctx.user.id
        s = existing
    else:
        s = SystemSetting(
            setting_key=setting_key,
            jurisdiction_id=body.jurisdiction_id,
            setting_value=body.setting_value,
            description=body.description,
            updated_by=ctx.user.id,
        )
        db.add(s)
    db.flush()

    record_audit_event(
        db,
        actor_user_id=ctx.user.id,
        actor_role_snapshot=ctx.role_snapshot(),
        jurisdiction_id=body.jurisdiction_id,
        action="system_setting_updated",
        target_type="system_setting",
        target_id=s.id,
        payload={"setting_key": setting_key},
        ip_address=ctx.ip_address,
        request_id=ctx.request_id,
    )
    db.commit()
    return {"setting_key": s.setting_key, "setting_value": s.setting_value}


@router.get("/reconciliation/{election_id}")
def get_reconciliation_report(
    election_id: uuid.UUID,
    ctx: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    election = db.execute(select(Election).where(Election.id == election_id)).scalar_one_or_none()
    if not election:
        raise DBESError(status_code=404, code="election_not_found", message_en="Election not found.")
    enforce_jurisdiction_permission(
        ctx, db, permission="audit:read", jurisdiction_id=election.jurisdiction_id
    )

    roll_total = db.execute(
        select(func.count(ElectoralRollEntry.id)).where(ElectoralRollEntry.election_id == election.id)
    ).scalar_one()
    roll_approved = db.execute(
        select(func.count(ElectoralRollEntry.id)).where(
            ElectoralRollEntry.election_id == election.id,
            ElectoralRollEntry.roll_status == "approved",
        )
    ).scalar_one()
    open_objections = db.execute(
        select(func.count(Objection.id)).where(
            Objection.election_id == election.id,
            Objection.status.in_(["filed", "assigned"]),
        )
    ).scalar_one()
    open_complaints = db.execute(
        select(func.count(Complaint.id)).where(
            Complaint.election_id == election.id,
            Complaint.status.in_(["submitted", "triage", "investigating"]),
        )
    ).scalar_one()

    return {
        "election_id": election.id,
        "election_code": election.code,
        "election_status": election.status,
        "roll_total": roll_total,
        "roll_approved": roll_approved,
        "open_objections": open_objections,
        "open_complaints": open_complaints,
        "reconciliation_ready": open_objections == 0 and open_complaints == 0,
        "demo_disclaimer": "Reconciliation report based on fictional demonstration dataset only.",
    }
