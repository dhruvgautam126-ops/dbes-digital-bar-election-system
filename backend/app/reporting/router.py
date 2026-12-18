"""Exportable CSV and PDF reporting for scrutiny officers and auditors."""

import csv
import io
import uuid

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response, StreamingResponse
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.advocates.models import Advocate
from app.audit.models import AuditEvent
from app.auth.models import User
from app.core.rbac import AuthContext, enforce_jurisdiction_permission, get_current_context
from app.database import get_db

router = APIRouter(prefix="/reporting", tags=["Exportable Reports (CSV / PDF)"])


def _render_simple_pdf(title: str, lines: list[str]) -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    width, height = A4
    y = height - 48
    c.setFont("Helvetica-Bold", 14)
    c.drawString(40, y, title)
    y -= 18
    c.setFont("Helvetica", 9)
    c.drawString(40, y, "DIGITAL BAR ELECTION SYSTEM (DBES) - FICTIONAL DEMONSTRATION REPORT ONLY")
    y -= 24
    c.setFont("Helvetica", 9)
    for line in lines:
        if y < 48:
            c.showPage()
            y = height - 48
            c.setFont("Helvetica", 9)
        c.drawString(40, y, line[:110])
        y -= 14
    c.save()
    return buf.getvalue()


@router.get("/scrutiny.csv")
def export_scrutiny_csv(
    jurisdiction_id: uuid.UUID | None = Query(default=None),
    ctx: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    enforce_jurisdiction_permission(ctx, db, permission="scrutiny:export", jurisdiction_id=jurisdiction_id)
    stmt = select(Advocate, User).join(User, User.id == Advocate.user_id)
    if jurisdiction_id is not None:
        stmt = stmt.where(Advocate.primary_jurisdiction_id == jurisdiction_id)
    elif not ctx.is_global_admin:
        stmt = stmt.where(Advocate.primary_jurisdiction_id.in_(ctx.allowed_jurisdictions))

    rows = db.execute(stmt.order_by(Advocate.bar_enrollment_number.asc())).all()
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(
        [
            "advocate_id",
            "full_name",
            "bar_enrollment_number",
            "enrollment_year",
            "verification_status",
            "eligibility_status",
            "status_note",
            "is_demo_record",
        ]
    )
    for adv, usr in rows:
        writer.writerow(
            [
                str(adv.id),
                usr.full_name,
                adv.bar_enrollment_number,
                adv.enrollment_year,
                adv.verification_status,
                adv.eligibility_status,
                adv.status_note or "",
                adv.is_demo_record,
            ]
        )

    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="dbes_scrutiny_report.csv"'},
    )


@router.get("/scrutiny.pdf")
def export_scrutiny_pdf(
    jurisdiction_id: uuid.UUID | None = Query(default=None),
    ctx: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    enforce_jurisdiction_permission(ctx, db, permission="scrutiny:export", jurisdiction_id=jurisdiction_id)
    stmt = select(Advocate, User).join(User, User.id == Advocate.user_id)
    if jurisdiction_id is not None:
        stmt = stmt.where(Advocate.primary_jurisdiction_id == jurisdiction_id)
    elif not ctx.is_global_admin:
        stmt = stmt.where(Advocate.primary_jurisdiction_id.in_(ctx.allowed_jurisdictions))
    rows = db.execute(stmt.order_by(Advocate.bar_enrollment_number.asc())).all()

    lines = [
        f"{adv.bar_enrollment_number} | {usr.full_name} | Ver: {adv.verification_status} | Elig: {adv.eligibility_status}"
        for adv, usr in rows
    ]
    pdf_bytes = _render_simple_pdf("DBES Scrutiny Verification Report (Demo)", lines)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="dbes_scrutiny_report.pdf"'},
    )


@router.get("/audit.csv")
def export_audit_csv(
    jurisdiction_id: uuid.UUID | None = Query(default=None),
    ctx: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    enforce_jurisdiction_permission(ctx, db, permission="audit:export", jurisdiction_id=jurisdiction_id)
    stmt = select(AuditEvent)
    if jurisdiction_id is not None:
        stmt = stmt.where(AuditEvent.jurisdiction_id == jurisdiction_id)
    elif not ctx.is_global_admin:
        stmt = stmt.where(AuditEvent.jurisdiction_id.in_(ctx.allowed_jurisdictions))
    rows = db.execute(stmt.order_by(AuditEvent.sequence_no.desc()).limit(1000)).scalars().all()

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(
        ["sequence_no", "created_at", "action", "target_type", "target_id", "actor_role", "event_hash"]
    )
    for ev in rows:
        writer.writerow(
            [
                ev.sequence_no,
                ev.created_at.isoformat(),
                ev.action,
                ev.target_type,
                ev.target_id or "",
                ev.actor_role_snapshot,
                ev.event_hash,
            ]
        )
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="dbes_audit_report.csv"'},
    )


@router.get("/audit.pdf")
def export_audit_pdf(
    jurisdiction_id: uuid.UUID | None = Query(default=None),
    ctx: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    enforce_jurisdiction_permission(ctx, db, permission="audit:export", jurisdiction_id=jurisdiction_id)
    stmt = select(AuditEvent)
    if jurisdiction_id is not None:
        stmt = stmt.where(AuditEvent.jurisdiction_id == jurisdiction_id)
    elif not ctx.is_global_admin:
        stmt = stmt.where(AuditEvent.jurisdiction_id.in_(ctx.allowed_jurisdictions))
    rows = db.execute(stmt.order_by(AuditEvent.sequence_no.desc()).limit(250)).scalars().all()
    lines = [
        f"#{ev.sequence_no} | {ev.created_at.strftime('%Y-%m-%d %H:%M')} | {ev.action} | {ev.target_type} | {ev.event_hash[:16]}..."
        for ev in rows
    ]
    pdf_bytes = _render_simple_pdf("DBES Hash-Chained Audit Report (Demo)", lines)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="dbes_audit_report.pdf"'},
    )
