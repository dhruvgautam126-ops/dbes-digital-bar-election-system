"""User directory, RBAC assignments, session revocation, and election officer management."""

from datetime import datetime, timezone
import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.auth.models import User, UserSession
from app.core.audit_chain import record_audit_event, record_security_event
from app.core.exceptions import DBESError
from app.core.pagination import PageParams, build_paginated_response
from app.core.rbac import AuthContext, enforce_jurisdiction_permission, get_current_context
from app.core.security import sanitize_text
from app.database import get_db
from app.jurisdictions.models import Jurisdiction
from app.users.models import ElectionOfficer, Role, UserRoleAssignment
from app.users.schemas import AppointOfficerRequest, AssignRoleRequest, OfficerOut, RoleOut

router = APIRouter(prefix="/users", tags=["Users, RBAC & Officers"])


@router.get("/roles", response_model=list[RoleOut])
def list_roles(
    ctx: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    enforce_jurisdiction_permission(ctx, db, permission="users:read", jurisdiction_id=None)
    roles = db.execute(select(Role).order_by(Role.code.asc())).scalars().all()
    return [
        RoleOut(
            id=r.id,
            code=r.code,
            name=r.name,
            name_hi=r.name_hi,
            description=r.description,
            is_restricted_mfa_required=r.is_restricted_mfa_required,
        )
        for r in roles
    ]


@router.get("/")
def list_users(
    jurisdiction_id: uuid.UUID | None = Query(default=None),
    search: str | None = Query(default=None, max_length=100),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    ctx: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    enforce_jurisdiction_permission(ctx, db, permission="users:read", jurisdiction_id=jurisdiction_id)
    params = PageParams(page=page, page_size=page_size)

    stmt = select(User).where(User.soft_deleted_at.is_(None))
    if jurisdiction_id is not None:
        user_ids_in_jur = select(UserRoleAssignment.user_id).where(
            UserRoleAssignment.jurisdiction_id == jurisdiction_id,
            UserRoleAssignment.is_active.is_(True),
        )
        stmt = stmt.where(User.id.in_(user_ids_in_jur))
    elif not ctx.is_global_admin:
        user_ids_in_allowed = select(UserRoleAssignment.user_id).where(
            UserRoleAssignment.jurisdiction_id.in_(ctx.allowed_jurisdictions),
            UserRoleAssignment.is_active.is_(True),
        )
        stmt = stmt.where(User.id.in_(user_ids_in_allowed))

    if search:
        term = f"%{search.strip()}%"
        stmt = stmt.where((User.full_name.ilike(term)) | (User.email.ilike(term)))

    total = db.execute(select(func.count()).select_from(stmt.subquery())).scalar_one()
    users = db.execute(
        stmt.order_by(User.created_at.desc()).offset(params.offset).limit(params.page_size)
    ).scalars().all()

    items = []
    for u in users:
        assigns = db.execute(
            select(UserRoleAssignment, Role, Jurisdiction)
            .join(Role, Role.id == UserRoleAssignment.role_id)
            .outerjoin(Jurisdiction, Jurisdiction.id == UserRoleAssignment.jurisdiction_id)
            .where(UserRoleAssignment.user_id == u.id, UserRoleAssignment.is_active.is_(True))
        ).all()
        items.append(
            {
                "id": u.id,
                "email": u.email,
                "full_name": u.full_name,
                "full_name_hi": u.full_name_hi,
                "preferred_language": u.preferred_language,
                "mfa_enabled": u.mfa_enabled,
                "is_active": u.is_active,
                "created_at": u.created_at,
                "roles": [
                    {
                        "assignment_id": str(a.id),
                        "role_code": r.code,
                        "jurisdiction_id": str(j.id) if j else None,
                        "jurisdiction_code": j.code if j else "GLOBAL",
                    }
                    for a, r, j in assigns
                ],
            }
        )
    return build_paginated_response(items, total, params)


@router.post("/{user_id}/roles", status_code=status.HTTP_201_CREATED)
def assign_role(
    user_id: uuid.UUID,
    body: AssignRoleRequest,
    ctx: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    enforce_jurisdiction_permission(
        ctx, db, permission="users:manage_roles", jurisdiction_id=body.jurisdiction_id
    )
    target_user = db.execute(select(User).where(User.id == user_id)).scalar_one_or_none()
    if not target_user:
        raise DBESError(status_code=404, code="user_not_found", message_en="User not found.")

    role = db.execute(select(Role).where(Role.code == body.role_code)).scalar_one_or_none()
    if not role:
        raise DBESError(status_code=404, code="role_not_found", message_en="Role not found.")

    if role.code not in ("super_admin", "global_auditor") and body.jurisdiction_id is None:
        raise DBESError(
            status_code=400,
            code="jurisdiction_required_for_role",
            message_en="Jurisdiction ID is mandatory for jurisdiction-scoped roles.",
        )

    existing = db.execute(
        select(UserRoleAssignment).where(
            UserRoleAssignment.user_id == user_id,
            UserRoleAssignment.role_id == role.id,
            UserRoleAssignment.jurisdiction_id == body.jurisdiction_id,
        )
    ).scalar_one_or_none()
    if existing:
        existing.is_active = True
        existing.revoked_at = None
        existing.reason = sanitize_text(body.reason)
        existing.granted_by = ctx.user.id
        assignment = existing
    else:
        assignment = UserRoleAssignment(
            user_id=user_id,
            role_id=role.id,
            jurisdiction_id=body.jurisdiction_id,
            granted_by=ctx.user.id,
            reason=sanitize_text(body.reason),
            is_active=True,
        )
        db.add(assignment)
        db.flush()

    record_audit_event(
        db,
        actor_user_id=ctx.user.id,
        actor_role_snapshot=ctx.role_snapshot(),
        jurisdiction_id=body.jurisdiction_id,
        action="role_assigned",
        target_type="user_role_assignment",
        target_id=assignment.id,
        payload={"target_user_id": str(user_id), "role": role.code, "reason": body.reason},
        ip_address=ctx.ip_address,
        request_id=ctx.request_id,
    )
    db.commit()
    return {"assignment_id": assignment.id, "role_code": role.code, "is_active": True}


@router.delete("/role-assignments/{assignment_id}")
def revoke_role_assignment(
    assignment_id: uuid.UUID,
    reason: str = Query(min_length=4, max_length=255),
    ctx: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    assignment = db.execute(
        select(UserRoleAssignment).where(UserRoleAssignment.id == assignment_id)
    ).scalar_one_or_none()
    if not assignment:
        raise DBESError(status_code=404, code="assignment_not_found", message_en="Role assignment not found.")

    enforce_jurisdiction_permission(
        ctx, db, permission="users:manage_roles", jurisdiction_id=assignment.jurisdiction_id
    )
    now = datetime.now(timezone.utc)
    assignment.is_active = False
    assignment.revoked_at = now
    assignment.reason = sanitize_text(reason)

    sessions = db.execute(
        select(UserSession).where(UserSession.user_id == assignment.user_id, UserSession.revoked_at.is_(None))
    ).scalars().all()
    for s in sessions:
        s.revoked_at = now
        s.revoke_reason = "access_revoked"

    record_security_event(
        db,
        event_type="access_revoked",
        severity="info",
        user_id=assignment.user_id,
        jurisdiction_id=assignment.jurisdiction_id,
        ip_address=ctx.ip_address,
        details={"assignment_id": str(assignment_id), "revoked_by": str(ctx.user.id), "reason": reason},
    )
    record_audit_event(
        db,
        actor_user_id=ctx.user.id,
        actor_role_snapshot=ctx.role_snapshot(),
        jurisdiction_id=assignment.jurisdiction_id,
        action="role_revoked",
        target_type="user_role_assignment",
        target_id=assignment.id,
        payload={"reason": reason},
        ip_address=ctx.ip_address,
        request_id=ctx.request_id,
    )
    db.commit()
    return {"revoked": True, "sessions_terminated": len(sessions)}


@router.get("/officers", response_model=list[OfficerOut])
def list_officers(
    jurisdiction_id: uuid.UUID | None = Query(default=None),
    ctx: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    enforce_jurisdiction_permission(ctx, db, permission="users:read", jurisdiction_id=jurisdiction_id)
    stmt = (
        select(ElectionOfficer, User, Jurisdiction)
        .join(User, User.id == ElectionOfficer.user_id)
        .join(Jurisdiction, Jurisdiction.id == ElectionOfficer.jurisdiction_id)
    )
    if jurisdiction_id is not None:
        stmt = stmt.where(ElectionOfficer.jurisdiction_id == jurisdiction_id)
    elif not ctx.is_global_admin:
        stmt = stmt.where(ElectionOfficer.jurisdiction_id.in_(ctx.allowed_jurisdictions))

    rows = db.execute(stmt.order_by(ElectionOfficer.appointed_at.desc())).all()
    return [
        OfficerOut(
            id=o.id,
            user_id=u.id,
            user_name=u.full_name,
            user_email=u.email,
            jurisdiction_id=j.id,
            jurisdiction_code=j.code,
            officer_code=o.officer_code,
            designation_en=o.designation_en,
            designation_hi=o.designation_hi,
            assignment_scope=o.assignment_scope,
            max_active_reviews=o.max_active_reviews,
            is_active=o.is_active,
            appointed_at=o.appointed_at,
        )
        for o, u, j in rows
    ]


@router.post("/officers", response_model=OfficerOut, status_code=status.HTTP_201_CREATED)
def appoint_officer(
    body: AppointOfficerRequest,
    ctx: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    enforce_jurisdiction_permission(
        ctx, db, permission="users:manage_officers", jurisdiction_id=body.jurisdiction_id
    )
    user = db.execute(select(User).where(User.id == body.user_id)).scalar_one_or_none()
    jur = db.execute(select(Jurisdiction).where(Jurisdiction.id == body.jurisdiction_id)).scalar_one_or_none()
    role = db.execute(select(Role).where(Role.code == body.role_code)).scalar_one_or_none()
    if not user or not jur or not role:
        raise DBESError(status_code=404, code="entity_not_found", message_en="User, jurisdiction, or role not found.")

    officer = ElectionOfficer(
        user_id=user.id,
        jurisdiction_id=jur.id,
        officer_code=body.officer_code.strip(),
        designation_en=sanitize_text(body.designation_en) or body.designation_en,
        designation_hi=sanitize_text(body.designation_hi) or body.designation_hi,
        assignment_scope=body.assignment_scope,
        max_active_reviews=body.max_active_reviews,
        appointed_by=ctx.user.id,
        is_active=True,
    )
    db.add(officer)

    existing_assign = db.execute(
        select(UserRoleAssignment).where(
            UserRoleAssignment.user_id == user.id,
            UserRoleAssignment.role_id == role.id,
            UserRoleAssignment.jurisdiction_id == jur.id,
        )
    ).scalar_one_or_none()
    if not existing_assign:
        db.add(
            UserRoleAssignment(
                user_id=user.id,
                role_id=role.id,
                jurisdiction_id=jur.id,
                granted_by=ctx.user.id,
                reason=f"Appointed officer {officer.officer_code}",
                is_active=True,
            )
        )
    db.flush()

    record_audit_event(
        db,
        actor_user_id=ctx.user.id,
        actor_role_snapshot=ctx.role_snapshot(),
        jurisdiction_id=jur.id,
        action="officer_appointed",
        target_type="election_officer",
        target_id=officer.id,
        payload={"officer_code": officer.officer_code, "role": role.code},
        ip_address=ctx.ip_address,
        request_id=ctx.request_id,
    )
    db.commit()
    return OfficerOut(
        id=officer.id,
        user_id=user.id,
        user_name=user.full_name,
        user_email=user.email,
        jurisdiction_id=jur.id,
        jurisdiction_code=jur.code,
        officer_code=officer.officer_code,
        designation_en=officer.designation_en,
        designation_hi=officer.designation_hi,
        assignment_scope=officer.assignment_scope,
        max_active_reviews=officer.max_active_reviews,
        is_active=officer.is_active,
        appointed_at=officer.appointed_at,
    )
