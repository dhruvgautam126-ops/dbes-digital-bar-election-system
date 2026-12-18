"""Backend authentication, RBAC permission, MFA, and strict jurisdiction isolation guards."""

from dataclasses import dataclass
from datetime import datetime, timezone
import uuid

from fastapi import Depends, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
import jwt
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.models import User, UserSession
from app.core.audit_chain import record_security_event
from app.core.exceptions import DBESError
from app.core.security import decode_access_token
from app.database import get_db
from app.users.models import Permission, Role, RolePermission, UserRoleAssignment

_BEARER = HTTPBearer(auto_error=False)


@dataclass
class AuthContext:
    """Resolved authenticated actor with active roles, permissions, and jurisdiction scopes."""

    user: User
    session: UserSession
    mfa_verified: bool
    role_codes: set[str]
    global_permissions: set[str]
    jurisdiction_permissions: dict[uuid.UUID, set[str]]
    allowed_jurisdictions: set[uuid.UUID]
    ip_address: str | None
    request_id: str | None

    @property
    def is_global_admin(self) -> bool:
        return "super_admin" in self.role_codes or "global_auditor" in self.role_codes

    def role_snapshot(self) -> str:
        return ",".join(sorted(self.role_codes)) or "unassigned"

    def has_permission(self, permission_code: str, jurisdiction_id: uuid.UUID | None = None) -> bool:
        if permission_code in self.global_permissions:
            return True
        if jurisdiction_id is None:
            return any(permission_code in perms for perms in self.jurisdiction_permissions.values())
        return permission_code in self.jurisdiction_permissions.get(jurisdiction_id, set())


def get_current_context(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(_BEARER),
    db: Session = Depends(get_db),
) -> AuthContext:
    """Authenticate Bearer JWT, validate stateful session, and load RBAC & jurisdiction scopes."""
    if credentials is None or not credentials.credentials:
        raise DBESError(
            status_code=status.HTTP_401_UNAUTHORIZED,
            code="authentication_required",
            message_en="Authentication credentials were not provided.",
            message_hi="प्रमाणीकरण क्रेडेंशियल प्रदान नहीं किए गए।",
        )

    try:
        payload = decode_access_token(credentials.credentials)
        user_id = uuid.UUID(payload["sub"])
        session_id = uuid.UUID(payload["sid"])
    except (jwt.PyJWTError, KeyError, ValueError):
        raise DBESError(
            status_code=status.HTTP_401_UNAUTHORIZED,
            code="invalid_or_expired_token",
            message_en="Invalid or expired access token.",
            message_hi="अमान्य या समाप्त एक्सेस टोकन।",
        )

    now = datetime.now(timezone.utc)
    session = db.execute(
        select(UserSession).where(UserSession.id == session_id, UserSession.user_id == user_id)
    ).scalar_one_or_none()

    if (
        session is None
        or session.revoked_at is not None
        or session.expires_at <= now
    ):
        raise DBESError(
            status_code=status.HTTP_401_UNAUTHORIZED,
            code="session_revoked_or_expired",
            message_en="Session is no longer active. Please sign in again.",
            message_hi="सत्र अब सक्रिय नहीं है। कृपया पुनः साइन इन करें।",
        )

    user = db.execute(
        select(User).where(User.id == user_id, User.soft_deleted_at.is_(None))
    ).scalar_one_or_none()
    if user is None or not user.is_active:
        raise DBESError(
            status_code=status.HTTP_401_UNAUTHORIZED,
            code="account_inactive",
            message_en="User account is inactive or unavailable.",
            message_hi="उपयोगकर्ता खाता निष्क्रिय या अनुपलब्ध है।",
        )

    assignments = db.execute(
        select(UserRoleAssignment, Role)
        .join(Role, Role.id == UserRoleAssignment.role_id)
        .where(
            UserRoleAssignment.user_id == user.id,
            UserRoleAssignment.is_active.is_(True),
            UserRoleAssignment.revoked_at.is_(None),
        )
    ).all()

    role_codes: set[str] = set()
    global_permissions: set[str] = set()
    jurisdiction_permissions: dict[uuid.UUID, set[str]] = {}
    allowed_jurisdictions: set[uuid.UUID] = set()

    role_ids = [role.id for _, role in assignments]
    perm_map: dict[uuid.UUID, set[str]] = {rid: set() for rid in role_ids}
    if role_ids:
        rp_rows = db.execute(
            select(RolePermission.role_id, Permission.code)
            .join(Permission, Permission.id == RolePermission.permission_id)
            .where(RolePermission.role_id.in_(role_ids))
        ).all()
        for rid, perm_code in rp_rows:
            perm_map[rid].add(perm_code)

    for assignment, role in assignments:
        role_codes.add(role.code)
        perms = perm_map.get(role.id, set())
        if assignment.jurisdiction_id is None:
            global_permissions.update(perms)
        else:
            allowed_jurisdictions.add(assignment.jurisdiction_id)
            jurisdiction_permissions.setdefault(assignment.jurisdiction_id, set()).update(perms)

    session.last_used_at = now
    db.commit()

    return AuthContext(
        user=user,
        session=session,
        mfa_verified=bool(session.mfa_verified),
        role_codes=role_codes,
        global_permissions=global_permissions,
        jurisdiction_permissions=jurisdiction_permissions,
        allowed_jurisdictions=allowed_jurisdictions,
        ip_address=request.client.host if request.client else None,
        request_id=getattr(request.state, "request_id", None),
    )


def enforce_jurisdiction_permission(
    ctx: AuthContext,
    db: Session,
    *,
    permission: str,
    jurisdiction_id: uuid.UUID | None,
    require_mfa: bool = True,
) -> None:
    """Enforce MFA (when restricted), RBAC permission, and jurisdiction boundary on backend."""
    if require_mfa and ctx.user.mfa_enabled and not ctx.mfa_verified:
        record_security_event(
            db,
            event_type="mfa_verification_missing",
            severity="warning",
            user_id=ctx.user.id,
            jurisdiction_id=jurisdiction_id,
            ip_address=ctx.ip_address,
            details={"permission": permission},
        )
        db.commit()
        raise DBESError(
            status_code=status.HTTP_403_FORBIDDEN,
            code="mfa_required",
            message_en="Multi-factor authentication verification is required for this restricted action.",
            message_hi="इस प्रतिबंधित कार्य के लिए बहु-कारक प्रमाणीकरण (MFA) आवश्यक है।",
        )

    if ctx.has_permission(permission, jurisdiction_id=jurisdiction_id):
        return

    # Log cross-jurisdiction violation clearly when the user holds the permission in another jurisdiction
    is_cross_jurisdiction = jurisdiction_id is not None and ctx.has_permission(permission, jurisdiction_id=None)
    event_type = "cross_jurisdiction_denied" if is_cross_jurisdiction else "unauthorized_access"
    severity = "high" if is_cross_jurisdiction else "warning"

    record_security_event(
        db,
        event_type=event_type,
        severity=severity,
        user_id=ctx.user.id,
        jurisdiction_id=jurisdiction_id,
        ip_address=ctx.ip_address,
        details={
            "permission": permission,
            "requested_jurisdiction": str(jurisdiction_id) if jurisdiction_id else None,
            "allowed_jurisdictions": [str(j) for j in ctx.allowed_jurisdictions],
        },
    )
    db.commit()

    raise DBESError(
        status_code=status.HTTP_403_FORBIDDEN,
        code=event_type,
        message_en=(
            "Access denied: your account is not authorized for this jurisdiction."
            if is_cross_jurisdiction
            else "Access denied: insufficient permissions for this operation."
        ),
        message_hi=(
            "पहुँच अस्वीकृत: आपका खाता इस क्षेत्राधिकार के लिए अधिकृत नहीं है।"
            if is_cross_jurisdiction
            else "पहुँच अस्वीकृत: इस कार्य के लिए पर्याप्त अनुमतियाँ नहीं हैं।"
        ),
    )


def require_roles(*allowed_roles: str, require_mfa: bool = True):
    """Dependency requiring at least one role and verified MFA if enabled on the account."""

    def _dependency(
        ctx: AuthContext = Depends(get_current_context),
        db: Session = Depends(get_db),
    ) -> AuthContext:
        if require_mfa and ctx.user.mfa_enabled and not ctx.mfa_verified:
            raise DBESError(
                status_code=status.HTTP_403_FORBIDDEN,
                code="mfa_required",
                message_en="Multi-factor authentication verification is required.",
                message_hi="बहु-कारक प्रमाणीकरण सत्यापन आवश्यक है।",
            )
        if allowed_roles and not (ctx.role_codes & set(allowed_roles)):
            record_security_event(
                db,
                event_type="unauthorized_access",
                severity="warning",
                user_id=ctx.user.id,
                ip_address=ctx.ip_address,
                details={"required_roles": list(allowed_roles), "user_roles": sorted(ctx.role_codes)},
            )
            db.commit()
            raise DBESError(
                status_code=status.HTTP_403_FORBIDDEN,
                code="role_forbidden",
                message_en="Your assigned role does not allow access to this portal or endpoint.",
                message_hi="आपकी आवंटित भूमिका इस पोर्टल या एंडपॉइंट तक पहुँच की अनुमति नहीं देती है।",
            )
        return ctx

    return _dependency
