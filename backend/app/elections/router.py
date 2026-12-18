"""Election administration, schedules, electoral roll, and official notice endpoints."""

import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.audit_chain import record_audit_event
from app.core.exceptions import DBESError
from app.core.rbac import AuthContext, enforce_jurisdiction_permission, get_current_context
from app.core.security import sanitize_text
from app.database import get_db
from app.elections.models import Election, ElectoralRollEntry, PublicNotice
from app.elections.schemas import (
    ElectionCreateRequest,
    ElectionOut,
    ElectionUpdateRequest,
    NoticeCreateRequest,
)
from app.jurisdictions.models import ElectionRuleset, Jurisdiction

router = APIRouter(prefix="/elections", tags=["Elections, Schedules & Notices"])


def _serialize_election(db: Session, e: Election) -> ElectionOut:
    jur = db.execute(select(Jurisdiction).where(Jurisdiction.id == e.jurisdiction_id)).scalar_one()
    return ElectionOut(
        id=e.id,
        jurisdiction_id=e.jurisdiction_id,
        jurisdiction_code=jur.code,
        ruleset_id=e.ruleset_id,
        code=e.code,
        title_en=e.title_en,
        title_hi=e.title_hi,
        description_en=e.description_en,
        description_hi=e.description_hi,
        election_year=e.election_year,
        status=e.status,
        schedule_events=e.schedule_events or [],
        posts_config=e.posts_config or [],
        is_demo=e.is_demo,
        created_at=e.created_at,
    )


@router.get("/", response_model=list[ElectionOut])
def list_elections(
    jurisdiction_id: uuid.UUID | None = Query(default=None),
    ctx: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    stmt = select(Election)
    if jurisdiction_id is not None:
        stmt = stmt.where(Election.jurisdiction_id == jurisdiction_id)
    elif not ctx.is_global_admin and ctx.allowed_jurisdictions:
        stmt = stmt.where(Election.jurisdiction_id.in_(ctx.allowed_jurisdictions))
    rows = db.execute(stmt.order_by(Election.election_year.desc(), Election.created_at.desc())).scalars().all()
    return [_serialize_election(db, e) for e in rows]


@router.post("/", response_model=ElectionOut, status_code=status.HTTP_201_CREATED)
def create_election(
    body: ElectionCreateRequest,
    ctx: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    enforce_jurisdiction_permission(
        ctx, db, permission="elections:configure", jurisdiction_id=body.jurisdiction_id
    )
    jur = db.execute(select(Jurisdiction).where(Jurisdiction.id == body.jurisdiction_id)).scalar_one_or_none()
    if not jur:
        raise DBESError(status_code=404, code="jurisdiction_not_found", message_en="Jurisdiction not found.")

    if body.ruleset_id:
        ruleset = db.execute(
            select(ElectionRuleset).where(
                ElectionRuleset.id == body.ruleset_id,
                ElectionRuleset.jurisdiction_id == body.jurisdiction_id,
            )
        ).scalar_one_or_none()
    else:
        ruleset = db.execute(
            select(ElectionRuleset).where(
                ElectionRuleset.jurisdiction_id == body.jurisdiction_id,
                ElectionRuleset.is_active.is_(True),
            )
        ).scalar_one_or_none()

    if not ruleset:
        raise DBESError(status_code=404, code="ruleset_not_found", message_en="Active ruleset not found.")

    existing = db.execute(select(Election).where(Election.code == body.code)).scalar_one_or_none()
    if existing:
        raise DBESError(status_code=409, code="election_code_exists", message_en="Election code already exists.")

    election = Election(
        jurisdiction_id=jur.id,
        ruleset_id=ruleset.id,
        code=body.code.strip(),
        title_en=sanitize_text(body.title_en) or body.title_en,
        title_hi=sanitize_text(body.title_hi) or body.title_hi,
        description_en=sanitize_text(body.description_en) or body.description_en,
        description_hi=sanitize_text(body.description_hi) or body.description_hi,
        election_year=body.election_year,
        status=body.status,
        schedule_events=body.schedule_events,
        posts_config=body.posts_config,
        is_demo=True,
        created_by=ctx.user.id,
    )
    db.add(election)
    db.flush()

    record_audit_event(
        db,
        actor_user_id=ctx.user.id,
        actor_role_snapshot=ctx.role_snapshot(),
        jurisdiction_id=jur.id,
        action="election_created",
        target_type="election",
        target_id=election.id,
        payload={"code": election.code, "status": election.status},
        ip_address=ctx.ip_address,
        request_id=ctx.request_id,
    )
    db.commit()
    return _serialize_election(db, election)


@router.patch("/{election_id}", response_model=ElectionOut)
def update_election(
    election_id: uuid.UUID,
    body: ElectionUpdateRequest,
    ctx: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    election = db.execute(select(Election).where(Election.id == election_id)).scalar_one_or_none()
    if not election:
        raise DBESError(status_code=404, code="election_not_found", message_en="Election not found.")

    enforce_jurisdiction_permission(
        ctx, db, permission="elections:configure", jurisdiction_id=election.jurisdiction_id
    )
    prev_status = election.status
    if body.status is not None:
        election.status = body.status
    if body.title_en is not None:
        election.title_en = sanitize_text(body.title_en) or election.title_en
    if body.title_hi is not None:
        election.title_hi = sanitize_text(body.title_hi) or election.title_hi
    if body.schedule_events is not None:
        election.schedule_events = body.schedule_events

    record_audit_event(
        db,
        actor_user_id=ctx.user.id,
        actor_role_snapshot=ctx.role_snapshot(),
        jurisdiction_id=election.jurisdiction_id,
        action="election_updated",
        target_type="election",
        target_id=election.id,
        payload={"previous_status": prev_status, "new_status": election.status},
        ip_address=ctx.ip_address,
        request_id=ctx.request_id,
    )
    db.commit()
    return _serialize_election(db, election)


@router.get("/{election_id}/roll")
def get_restricted_electoral_roll(
    election_id: uuid.UUID,
    ctx: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    election = db.execute(select(Election).where(Election.id == election_id)).scalar_one_or_none()
    if not election:
        raise DBESError(status_code=404, code="election_not_found", message_en="Election not found.")

    enforce_jurisdiction_permission(
        ctx, db, permission="scrutiny:review", jurisdiction_id=election.jurisdiction_id
    )
    entries = db.execute(
        select(ElectoralRollEntry)
        .where(ElectoralRollEntry.election_id == election.id)
        .order_by(ElectoralRollEntry.roll_serial_number.asc())
    ).scalars().all()
    return [
        {
            "id": e.id,
            "election_id": e.election_id,
            "advocate_id": e.advocate_id,
            "roll_serial_number": e.roll_serial_number,
            "public_display_name": e.public_display_name,
            "masked_enrollment_ref": e.masked_enrollment_ref,
            "eligibility_state": e.eligibility_state,
            "roll_status": e.roll_status,
            "verified_at": e.verified_at,
            "verification_reason": e.verification_reason,
        }
        for e in entries
    ]


@router.get("/notices")
def list_notices(
    jurisdiction_id: uuid.UUID | None = Query(default=None),
    ctx: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    stmt = select(PublicNotice)
    if jurisdiction_id is not None:
        stmt = stmt.where(PublicNotice.jurisdiction_id == jurisdiction_id)
    elif not ctx.is_global_admin and ctx.allowed_jurisdictions:
        stmt = stmt.where(PublicNotice.jurisdiction_id.in_(ctx.allowed_jurisdictions))
    rows = db.execute(stmt.order_by(PublicNotice.published_at.desc())).scalars().all()
    return [
        {
            "id": n.id,
            "jurisdiction_id": n.jurisdiction_id,
            "election_id": n.election_id,
            "notice_number": n.notice_number,
            "notice_type": n.notice_type,
            "title_en": n.title_en,
            "title_hi": n.title_hi,
            "body_en": n.body_en,
            "body_hi": n.body_hi,
            "attachment_demo_name": n.attachment_demo_name,
            "is_published": n.is_published,
            "published_at": n.published_at,
        }
        for n in rows
    ]


@router.post("/{election_id}/notices", status_code=status.HTTP_201_CREATED)
def publish_notice(
    election_id: uuid.UUID,
    body: NoticeCreateRequest,
    ctx: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    election = db.execute(select(Election).where(Election.id == election_id)).scalar_one_or_none()
    if not election:
        raise DBESError(status_code=404, code="election_not_found", message_en="Election not found.")
    enforce_jurisdiction_permission(
        ctx, db, permission="elections:configure", jurisdiction_id=election.jurisdiction_id
    )
    notice = PublicNotice(
        jurisdiction_id=election.jurisdiction_id,
        election_id=election.id,
        notice_number=body.notice_number.strip(),
        notice_type=body.notice_type,
        title_en=sanitize_text(body.title_en) or body.title_en,
        title_hi=sanitize_text(body.title_hi) or body.title_hi,
        body_en=sanitize_text(body.body_en) or body.body_en,
        body_hi=sanitize_text(body.body_hi) or body.body_hi,
        attachment_demo_name=sanitize_text(body.attachment_demo_name),
        is_published=body.is_published,
        published_by=ctx.user.id,
    )
    db.add(notice)
    db.flush()

    record_audit_event(
        db,
        actor_user_id=ctx.user.id,
        actor_role_snapshot=ctx.role_snapshot(),
        jurisdiction_id=election.jurisdiction_id,
        action="public_notice_published",
        target_type="public_notice",
        target_id=notice.id,
        payload={"notice_number": notice.notice_number, "type": notice.notice_type},
        ip_address=ctx.ip_address,
        request_id=ctx.request_id,
    )
    db.commit()
    return {"id": notice.id, "notice_number": notice.notice_number, "is_published": notice.is_published}
