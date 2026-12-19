"""Authentication endpoints: registration, login throttling, MFA, sessions, recovery."""

from datetime import datetime, timedelta, timezone
import secrets
import uuid

from fastapi import APIRouter, Depends, Header, Request, status
import jwt
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.advocates.models import Advocate
from app.auth.models import User, UserSession
from app.auth.schemas import (
    DemoOtpRequest,
    DemoOtpVerifyRequest,
    LoginRequest,
    MfaVerifyRequest,
    PasswordChangeRequest,
    PasswordRecoveryConfirmRequest,
    PasswordRecoveryRequest,
    PreferencesUpdateRequest,
    RefreshRequest,
    RegisterAdvocateRequest,
    RoleScopeOut,
    TokenResponse,
    UserMeOut,
)
from app.config import get_settings
from app.core.audit_chain import record_audit_event, record_security_event
from app.core.exceptions import DBESError
from app.core.rbac import AuthContext, get_current_context
from app.core.security import (
    constant_time_equals,
    create_access_token,
    decode_access_token,
    generate_token_pair_secret,
    generate_totp_secret,
    get_totp_provisioning_uri,
    hash_password,
    mask_phone_number,
    sanitize_text,
    sha256_hex,
    verify_password,
    verify_totp_code,
)
from app.database import get_db
from app.jurisdictions.models import Jurisdiction
from app.notifications.models import Notification
from app.users.models import Permission, Role, RolePermission, UserRoleAssignment

router = APIRouter(prefix="/auth", tags=["Authentication & Sessions"])


def _build_user_me(db: Session, user: User, mfa_verified: bool) -> UserMeOut:
    rows = db.execute(
        select(UserRoleAssignment, Role, Jurisdiction)
        .join(Role, Role.id == UserRoleAssignment.role_id)
        .outerjoin(Jurisdiction, Jurisdiction.id == UserRoleAssignment.jurisdiction_id)
        .where(
            UserRoleAssignment.user_id == user.id,
            UserRoleAssignment.is_active.is_(True),
            UserRoleAssignment.revoked_at.is_(None),
        )
    ).all()

    role_ids = [r.id for _, r, _ in rows]
    perms: set[str] = set()
    if role_ids:
        perm_rows = db.execute(
            select(Permission.code)
            .join(RolePermission, RolePermission.permission_id == Permission.id)
            .where(RolePermission.role_id.in_(role_ids))
        ).scalars().all()
        perms.update(perm_rows)

    scopes = [
        RoleScopeOut(
            role_code=role.code,
            role_name=role.name,
            role_name_hi=role.name_hi,
            jurisdiction_id=jur.id if jur else None,
            jurisdiction_code=jur.code if jur else None,
            jurisdiction_name_en=jur.name_en if jur else None,
        )
        for _, role, jur in rows
    ]

    return UserMeOut(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        full_name_hi=user.full_name_hi,
        preferred_language=user.preferred_language,
        mfa_enabled=user.mfa_enabled,
        mfa_verified=mfa_verified,
        is_demo_account=user.is_demo_account,
        roles=scopes,
        permissions=sorted(perms),
        last_login_at=user.last_login_at,
    )


def _issue_session_tokens(
    db: Session, *, user: User, mfa_verified: bool, request: Request
) -> TokenResponse:
    settings = get_settings()
    now = datetime.now(timezone.utc)
    refresh_raw = generate_token_pair_secret()
    session = UserSession(
        user_id=user.id,
        refresh_token_hash=sha256_hex(refresh_raw),
        mfa_verified=mfa_verified,
        ip_address=request.client.host if request.client else None,
        user_agent=(request.headers.get("user-agent") or "")[:255],
        expires_at=now + timedelta(hours=settings.dbes_refresh_token_expire_hours),
    )
    db.add(session)
    db.flush()

    user_me = _build_user_me(db, user, mfa_verified=mfa_verified)
    role_codes = [r.role_code for r in user_me.roles]
    access_token, exp = create_access_token(
        user_id=user.id,
        session_id=session.id,
        mfa_verified=mfa_verified,
        roles=role_codes,
    )
    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_raw,
        expires_at=exp,
        mfa_required=False,
        user=user_me,
    )


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register_advocate(
    body: RegisterAdvocateRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    """Self-register a fictional demonstration advocate profile for GBA or BCUP."""
    existing_email = db.execute(select(User).where(User.email == body.email)).scalar_one_or_none()
    if existing_email:
        raise DBESError(
            status_code=status.HTTP_409_CONFLICT,
            code="email_already_registered",
            message_en="An account with this email already exists.",
            message_hi="इस ईमेल से एक खाता पहले से पंजीकृत है।",
        )

    existing_enroll = db.execute(
        select(Advocate).where(Advocate.bar_enrollment_number == body.bar_enrollment_number.strip())
    ).scalar_one_or_none()
    if existing_enroll:
        raise DBESError(
            status_code=status.HTTP_409_CONFLICT,
            code="enrollment_already_registered",
            message_en="This demo Bar enrollment reference is already registered.",
            message_hi="यह डेमो बार नामांकन संदर्भ पहले से पंजीकृत है।",
        )

    jurisdiction = db.execute(
        select(Jurisdiction).where(Jurisdiction.code == body.jurisdiction_code, Jurisdiction.is_active.is_(True))
    ).scalar_one_or_none()
    if not jurisdiction:
        raise DBESError(
            status_code=status.HTTP_404_NOT_FOUND,
            code="jurisdiction_not_found",
            message_en="Selected jurisdiction was not found.",
        )

    advocate_role = db.execute(select(Role).where(Role.code == "advocate")).scalar_one_or_none()
    if not advocate_role:
        raise DBESError(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            code="role_not_seeded",
            message_en="Advocate role definition is missing.",
        )

    user = User(
        email=body.email,
        phone_masked=mask_phone_number(body.phone_number) if body.phone_number else None,
        password_hash=hash_password(body.password),
        full_name=sanitize_text(body.full_name) or body.full_name,
        full_name_hi=sanitize_text(body.full_name_hi),
        preferred_language=body.preferred_language,
        mfa_enabled=False,
        is_active=True,
        is_verified=False,
        is_demo_account=True,
    )
    db.add(user)
    db.flush()

    db.add(
        UserRoleAssignment(
            user_id=user.id,
            role_id=advocate_role.id,
            jurisdiction_id=jurisdiction.id,
            reason="Self-registration in fictional demonstration portal",
            is_active=True,
        )
    )

    advocate = Advocate(
        user_id=user.id,
        primary_jurisdiction_id=jurisdiction.id,
        bar_enrollment_number=body.bar_enrollment_number.strip(),
        cop_number=sanitize_text(body.cop_number),
        enrollment_year=body.enrollment_year,
        practice_city=sanitize_text(body.practice_city) or body.practice_city,
        chamber_address_demo=sanitize_text(body.chamber_address_demo),
        verification_status="submitted",
        eligibility_status="submitted",
        status_note="Initial self-registration submitted for human scrutiny review.",
        is_demo_record=True,
    )
    db.add(advocate)
    db.flush()

    db.add(
        Notification(
            user_id=user.id,
            jurisdiction_id=jurisdiction.id,
            category="verification",
            title_en="Demo Advocate Registration Submitted",
            title_hi="डेमो अधिवक्ता पंजीकरण प्रस्तुत किया गया",
            body_en=(
                f"Your fictional demo profile ({advocate.bar_enrollment_number}) is marked Submitted "
                f"under {jurisdiction.name_en}. Upload demo documents to proceed to human review."
            ),
            body_hi=(
                f"आपकी काल्पनिक डेमो प्रोफ़ाइल ({advocate.bar_enrollment_number}) {jurisdiction.name_hi} के अंतर्गत "
                "प्रस्तुत (Submitted) के रूप में दर्ज की गई है।"
            ),
            related_entity_type="advocate",
            related_entity_id=advocate.id,
        )
    )

    record_audit_event(
        db,
        actor_user_id=user.id,
        actor_role_snapshot="advocate",
        jurisdiction_id=jurisdiction.id,
        action="advocate_registered",
        target_type="advocate",
        target_id=advocate.id,
        payload={"jurisdiction": jurisdiction.code, "enrollment_ref": advocate.bar_enrollment_number},
        ip_address=request.client.host if request.client else None,
        request_id=getattr(request.state, "request_id", None),
    )

    token_resp = _issue_session_tokens(db, user=user, mfa_verified=True, request=request)
    db.commit()
    return token_resp


@router.post("/login", response_model=TokenResponse)
def login(body: LoginRequest, request: Request, db: Session = Depends(get_db)):
    """Authenticate user with Argon2id, login throttling, and optional MFA challenge."""
    settings = get_settings()
    now = datetime.now(timezone.utc)
    ip_addr = request.client.host if request.client else None
    ua = request.headers.get("user-agent")

    user = db.execute(
        select(User).where(User.email == body.email, User.soft_deleted_at.is_(None))
    ).scalar_one_or_none()

    if user is None:
        record_security_event(
            db,
            event_type="login_failed",
            severity="info",
            ip_address=ip_addr,
            user_agent=ua,
            details={"email": body.email, "reason": "unknown_user"},
        )
        db.commit()
        raise DBESError(
            status_code=status.HTTP_401_UNAUTHORIZED,
            code="invalid_credentials",
            message_en="Invalid email or password.",
            message_hi="अमान्य ईमेल या पासवर्ड।",
        )

    if user.locked_until and user.locked_until > now:
        record_security_event(
            db,
            event_type="login_blocked_locked",
            severity="warning",
            user_id=user.id,
            ip_address=ip_addr,
            user_agent=ua,
            details={"locked_until": user.locked_until.isoformat()},
        )
        db.commit()
        raise DBESError(
            status_code=status.HTTP_423_LOCKED,
            code="account_locked",
            message_en="Account temporarily locked due to repeated failed login attempts.",
            message_hi="बार-बार असफल लॉगिन प्रयासों के कारण खाता अस्थायी रूप से लॉक किया गया है।",
        )

    if not user.is_active or not verify_password(body.password, user.password_hash):
        user.failed_login_count += 1
        if user.failed_login_count >= settings.dbes_login_max_attempts:
            user.locked_until = now + timedelta(minutes=settings.dbes_login_lockout_minutes)
            record_security_event(
                db,
                event_type="account_locked",
                severity="high",
                user_id=user.id,
                ip_address=ip_addr,
                user_agent=ua,
                details={"failed_attempts": user.failed_login_count},
            )
        else:
            record_security_event(
                db,
                event_type="login_failed",
                severity="warning",
                user_id=user.id,
                ip_address=ip_addr,
                user_agent=ua,
                details={"failed_attempts": user.failed_login_count},
            )
        db.commit()
        raise DBESError(
            status_code=status.HTTP_401_UNAUTHORIZED,
            code="invalid_credentials",
            message_en="Invalid email or password.",
            message_hi="अमान्य ईमेल या पासवर्ड।",
        )

    user.failed_login_count = 0
    user.locked_until = None

    if user.mfa_enabled:
        if body.totp_code:
            if not user.mfa_secret_encrypted or not verify_totp_code(user.mfa_secret_encrypted, body.totp_code):
                record_security_event(
                    db,
                    event_type="mfa_failed",
                    severity="warning",
                    user_id=user.id,
                    ip_address=ip_addr,
                    user_agent=ua,
                    details={"stage": "login"},
                )
                db.commit()
                raise DBESError(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    code="invalid_mfa_code",
                    message_en="Invalid multi-factor authentication code.",
                    message_hi="अमान्य बहु-कारक प्रमाणीकरण (MFA) कोड।",
                )
        else:
            challenge_token, _ = create_access_token(
                user_id=user.id,
                session_id=uuid.uuid4(),
                mfa_verified=False,
                roles=["mfa_pending"],
                expires_minutes=5,
            )
            db.commit()
            return TokenResponse(mfa_required=True, challenge_token=challenge_token)

    user.last_login_at = now
    token_resp = _issue_session_tokens(db, user=user, mfa_verified=True, request=request)
    record_security_event(
        db,
        event_type="login_success",
        severity="info",
        user_id=user.id,
        ip_address=ip_addr,
        user_agent=ua,
        details={"mfa_used": user.mfa_enabled},
    )
    record_audit_event(
        db,
        actor_user_id=user.id,
        actor_role_snapshot=",".join(r.role_code for r in token_resp.user.roles) if token_resp.user else "user",
        jurisdiction_id=None,
        action="user_logged_in",
        target_type="user",
        target_id=user.id,
        payload={"mfa_verified": True},
        ip_address=ip_addr,
        request_id=getattr(request.state, "request_id", None),
    )
    db.commit()
    return token_resp


@router.post("/mfa/verify", response_model=TokenResponse)
def verify_mfa_challenge(body: MfaVerifyRequest, request: Request, db: Session = Depends(get_db)):
    """Complete a two-step MFA login challenge with a 6-digit TOTP code."""
    ip_addr = request.client.host if request.client else None
    try:
        payload = decode_access_token(body.challenge_token)
        if "mfa_pending" not in payload.get("roles", []):
            raise ValueError("Not an MFA challenge token")
        user_id = uuid.UUID(payload["sub"])
    except (jwt.PyJWTError, ValueError, KeyError):
        raise DBESError(
            status_code=status.HTTP_401_UNAUTHORIZED,
            code="invalid_mfa_challenge",
            message_en="Invalid or expired MFA challenge token.",
        )

    user = db.execute(select(User).where(User.id == user_id, User.is_active.is_(True))).scalar_one_or_none()
    if not user or not user.mfa_secret_encrypted or not verify_totp_code(user.mfa_secret_encrypted, body.totp_code):
        record_security_event(
            db,
            event_type="mfa_failed",
            severity="warning",
            user_id=user_id,
            ip_address=ip_addr,
            details={"stage": "challenge"},
        )
        db.commit()
        raise DBESError(
            status_code=status.HTTP_401_UNAUTHORIZED,
            code="invalid_mfa_code",
            message_en="Invalid multi-factor authentication code.",
            message_hi="अमान्य MFA कोड।",
        )

    user.last_login_at = datetime.now(timezone.utc)
    token_resp = _issue_session_tokens(db, user=user, mfa_verified=True, request=request)
    record_security_event(
        db,
        event_type="login_success",
        severity="info",
        user_id=user.id,
        ip_address=ip_addr,
        details={"mfa_used": True},
    )
    db.commit()
    return token_resp


@router.post("/mfa/setup")
def setup_mfa(ctx: AuthContext = Depends(get_current_context), db: Session = Depends(get_db)):
    """Generate a TOTP secret and provisioning URI for the authenticated account."""
    secret = generate_totp_secret()
    ctx.user.mfa_secret_encrypted = secret
    ctx.user.mfa_enabled = False
    db.commit()
    return {
        "totp_secret": secret,
        "provisioning_uri": get_totp_provisioning_uri(secret, ctx.user.email),
        "note": "Scan with an authenticator app and call /api/v1/auth/mfa/enable with a 6-digit code.",
    }


@router.post("/mfa/enable")
def enable_mfa(
    code: str,
    request: Request,
    ctx: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    """Verify and activate TOTP MFA on the authenticated account."""
    if not ctx.user.mfa_secret_encrypted or not verify_totp_code(ctx.user.mfa_secret_encrypted, code):
        raise DBESError(
            status_code=status.HTTP_400_BAD_REQUEST,
            code="invalid_mfa_code",
            message_en="Verification code did not match enrolled TOTP secret.",
        )
    ctx.user.mfa_enabled = True
    ctx.session.mfa_verified = True
    record_audit_event(
        db,
        actor_user_id=ctx.user.id,
        actor_role_snapshot=ctx.role_snapshot(),
        jurisdiction_id=None,
        action="mfa_enabled",
        target_type="user",
        target_id=ctx.user.id,
        ip_address=ctx.ip_address,
        request_id=ctx.request_id,
    )
    db.commit()
    return {"mfa_enabled": True}


@router.post("/refresh", response_model=TokenResponse)
def refresh_session(body: RefreshRequest, request: Request, db: Session = Depends(get_db)):
    """Rotate refresh token and issue a new access token if session is active."""
    now = datetime.now(timezone.utc)
    token_hash = sha256_hex(body.refresh_token)
    session = db.execute(
        select(UserSession).where(UserSession.refresh_token_hash == token_hash)
    ).scalar_one_or_none()

    if not session or session.revoked_at is not None or session.expires_at <= now:
        raise DBESError(
            status_code=status.HTTP_401_UNAUTHORIZED,
            code="invalid_refresh_token",
            message_en="Refresh token is invalid, expired, or revoked.",
        )

    user = db.execute(
        select(User).where(User.id == session.user_id, User.is_active.is_(True))
    ).scalar_one_or_none()
    if not user:
        raise DBESError(
            status_code=status.HTTP_401_UNAUTHORIZED,
            code="account_inactive",
            message_en="Account is inactive.",
        )

    new_refresh = generate_token_pair_secret()
    session.refresh_token_hash = sha256_hex(new_refresh)
    session.last_used_at = now
    user_me = _build_user_me(db, user, mfa_verified=session.mfa_verified)
    access_token, exp = create_access_token(
        user_id=user.id,
        session_id=session.id,
        mfa_verified=session.mfa_verified,
        roles=[r.role_code for r in user_me.roles],
    )
    db.commit()
    return TokenResponse(
        access_token=access_token,
        refresh_token=new_refresh,
        expires_at=exp,
        mfa_required=False,
        user=user_me,
    )


@router.post("/logout")
def logout(ctx: AuthContext = Depends(get_current_context), db: Session = Depends(get_db)):
    """Revoke the active stateful session immediately."""
    ctx.session.revoked_at = datetime.now(timezone.utc)
    ctx.session.revoke_reason = "user_logout"
    record_security_event(
        db,
        event_type="session_revoked",
        severity="info",
        user_id=ctx.user.id,
        ip_address=ctx.ip_address,
        details={"session_id": str(ctx.session.id), "reason": "user_logout"},
    )
    db.commit()
    return {"logged_out": True}


@router.post("/password-recovery/request")
def request_password_recovery(
    body: PasswordRecoveryRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    """Non-enumerating password recovery request workflow."""
    email = body.email.strip().lower()
    user = db.execute(select(User).where(User.email == email)).scalar_one_or_none()
    if user:
        raw_reset = generate_token_pair_secret()
        user.password_reset_token_hash = sha256_hex(raw_reset)
        user.password_reset_expires_at = datetime.now(timezone.utc) + timedelta(minutes=30)
        record_security_event(
            db,
            event_type="recovery_requested",
            severity="info",
            user_id=user.id,
            ip_address=request.client.host if request.client else None,
            details={"email": email},
        )
        record_audit_event(
            db,
            actor_user_id=user.id,
            actor_role_snapshot="recovery_workflow",
            jurisdiction_id=None,
            action="password_recovery_requested",
            target_type="user",
            target_id=user.id,
            ip_address=request.client.host if request.client else None,
        )
        db.commit()
    return {
        "accepted": True,
        "message_en": (
            "If an account matches this email, a recovery workflow request has been recorded. "
            "Restricted officer accounts also require administrative identity verification."
        ),
        "message_hi": (
            "यदि इस ईमेल से कोई खाता मेल खाता है, तो पुनर्प्राप्ति अनुरोध दर्ज किया गया है।"
        ),
    }


@router.post("/password-recovery/confirm")
def confirm_password_recovery(
    body: PasswordRecoveryConfirmRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    """Complete password recovery using hashed one-time token and revoke active sessions."""
    now = datetime.now(timezone.utc)
    email = body.email.strip().lower()
    user = db.execute(select(User).where(User.email == email)).scalar_one_or_none()
    if (
        not user
        or not user.password_reset_token_hash
        or not user.password_reset_expires_at
        or user.password_reset_expires_at <= now
        or user.password_reset_token_hash != sha256_hex(body.reset_token)
    ):
        raise DBESError(
            status_code=status.HTTP_400_BAD_REQUEST,
            code="invalid_recovery_token",
            message_en="Invalid or expired password recovery token.",
        )

    user.password_hash = hash_password(body.new_password)
    user.password_reset_token_hash = None
    user.password_reset_expires_at = None
    user.failed_login_count = 0
    user.locked_until = None

    active_sessions = db.execute(
        select(UserSession).where(UserSession.user_id == user.id, UserSession.revoked_at.is_(None))
    ).scalars().all()
    for s in active_sessions:
        s.revoked_at = now
        s.revoke_reason = "password_recovery"

    record_audit_event(
        db,
        actor_user_id=user.id,
        actor_role_snapshot="recovery_workflow",
        jurisdiction_id=None,
        action="password_recovery_completed",
        target_type="user",
        target_id=user.id,
        ip_address=request.client.host if request.client else None,
    )
    db.commit()
    return {"password_reset": True}


@router.get("/me", response_model=UserMeOut)
def get_me(ctx: AuthContext = Depends(get_current_context), db: Session = Depends(get_db)):
    """Return current authenticated user profile, roles, permissions, and jurisdiction scopes."""
    return _build_user_me(db, ctx.user, mfa_verified=ctx.mfa_verified)


@router.patch("/me/preferences", response_model=UserMeOut)
def update_my_preferences(
    body: PreferencesUpdateRequest,
    ctx: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    if body.preferred_language is not None:
        ctx.user.preferred_language = body.preferred_language
    if body.full_name is not None:
        ctx.user.full_name = sanitize_text(body.full_name) or ctx.user.full_name
    if body.full_name_hi is not None:
        ctx.user.full_name_hi = sanitize_text(body.full_name_hi)
    db.commit()
    return _build_user_me(db, ctx.user, mfa_verified=ctx.mfa_verified)


@router.post("/me/change-password")
def change_password(
    body: PasswordChangeRequest,
    ctx: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    if not verify_password(body.current_password, ctx.user.password_hash):
        raise DBESError(
            status_code=status.HTTP_400_BAD_REQUEST,
            code="incorrect_current_password",
            message_en="Current password does not match.",
        )
    ctx.user.password_hash = hash_password(body.new_password)
    record_audit_event(
        db,
        actor_user_id=ctx.user.id,
        actor_role_snapshot=ctx.role_snapshot(),
        jurisdiction_id=None,
        action="password_changed",
        target_type="user",
        target_id=ctx.user.id,
        ip_address=ctx.ip_address,
    )
    db.commit()
    return {"changed": True}


def _resolve_otp_target_user(
    db: Session,
    *,
    email: str | None,
    cop_number: str | None,
    phone_number: str | None,
    authorization: str | None,
) -> tuple[User, bool]:
    """Locate target advocate user from Bearer token, email/Gmail, CoP/enrollment ref, or unique phone."""
    if authorization and authorization.lower().startswith("bearer "):
        try:
            payload = decode_access_token(authorization.split(" ", 1)[1].strip())
            uid = uuid.UUID(payload["sub"])
            u = db.execute(select(User).where(User.id == uid, User.is_active.is_(True))).scalar_one_or_none()
            if u:
                return u, True
        except Exception:
            pass

    user: User | None = None
    if email:
        user = db.execute(
            select(User).where(User.email == email.strip().lower(), User.soft_deleted_at.is_(None))
        ).scalar_one_or_none()
    if not user and cop_number:
        ref = cop_number.strip()
        adv = db.execute(
            select(Advocate).where(or_(Advocate.cop_number == ref, Advocate.bar_enrollment_number == ref))
        ).scalar_one_or_none()
        if adv:
            user = db.execute(select(User).where(User.id == adv.user_id)).scalar_one_or_none()
    if not user and not email and not cop_number and phone_number:
        masked = mask_phone_number(phone_number)
        candidates = db.execute(
            select(User)
            .join(Advocate, Advocate.user_id == User.id)
            .where(
                or_(User.phone_masked == masked, User.otp_pending_phone == masked),
                User.is_active.is_(True),
                User.soft_deleted_at.is_(None),
            )
        ).scalars().all()
        if len(candidates) == 1:
            user = candidates[0]
        elif len(candidates) > 1:
            raise DBESError(
                status_code=status.HTTP_400_BAD_REQUEST,
                code="ambiguous_phone_lookup",
                message_en="Multiple demo profiles share those trailing 4 phone digits; enter your Gmail or CoP reference as well.",
                message_hi="एक से अधिक डेमो प्रोफ़ाइल के अंतिम 4 अंक समान हैं; कृपया ईमेल या CoP संदर्भ भी दर्ज करें।",
            )

    if not user or not user.is_active:
        raise DBESError(
            status_code=status.HTTP_404_NOT_FOUND,
            code="advocate_account_not_found",
            message_en="No demo advocate matched that email/Gmail, CoP/enrollment ref, or mobile number. Please register first.",
            message_hi="उस ईमेल/जीमेल, CoP संदर्भ या मोबाइल नंबर से कोई डेमो अधिवक्ता खाता नहीं मिला। कृपया पहले पंजीकरण करें।",
        )

    # Never allow simulated demo OTP to bypass TOTP MFA on restricted officer/admin accounts
    role_codes = db.execute(
        select(Role.code)
        .join(UserRoleAssignment, UserRoleAssignment.role_id == Role.id)
        .where(UserRoleAssignment.user_id == user.id, UserRoleAssignment.is_active.is_(True))
    ).scalars().all()
    if set(role_codes) - {"advocate"}:
        raise DBESError(
            status_code=status.HTTP_403_FORBIDDEN,
            code="otp_restricted_to_advocate",
            message_en="Restricted officer/admin accounts must sign in using password and TOTP MFA.",
            message_hi="प्रतिबंधित अधिकारी/प्रशासक खातों को पासवर्ड और TOTP MFA से लॉगिन करना आवश्यक है।",
        )
    return user, False


@router.post("/otp/request")
def request_simulated_demo_otp(
    body: DemoOtpRequest,
    request: Request,
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
):
    """Issue a simulated local 6-digit OTP for demo advocate verification (no real SMS sent)."""
    if not body.email and not body.cop_number and not body.phone_number and not authorization:
        raise DBESError(
            status_code=status.HTTP_400_BAD_REQUEST,
            code="identifier_required",
            message_en="Provide your demo mobile number, email/Gmail, or CoP reference.",
        )

    user, is_authenticated = _resolve_otp_target_user(
        db,
        email=body.email,
        cop_number=body.cop_number,
        phone_number=body.phone_number,
        authorization=authorization,
    )
    masked_phone = mask_phone_number(body.phone_number)
    if not is_authenticated and user.phone_masked and user.phone_masked != masked_phone:
        raise DBESError(
            status_code=status.HTTP_403_FORBIDDEN,
            code="phone_mismatch",
            message_en="Entered mobile number does not match the linked masked phone on this demo account.",
            message_hi="दर्ज किया गया मोबाइल नंबर इस डेमो खाते से जुड़े फ़ोन से मेल नहीं खाता।",
        )

    otp_code = f"{secrets.randbelow(900000) + 100000}"
    now = datetime.now(timezone.utc)
    user.otp_code_hash = sha256_hex(otp_code)
    user.otp_expires_at = now + timedelta(minutes=5)
    user.otp_attempts = 0
    user.otp_pending_phone = masked_phone

    record_audit_event(
        db,
        actor_user_id=user.id,
        actor_role_snapshot="advocate",
        jurisdiction_id=None,
        action="demo_otp_requested",
        target_type="user",
        target_id=user.id,
        payload={"masked_phone": masked_phone, "delivery_mode": "simulated_local_demo_only"},
        ip_address=request.client.host if request.client else None,
        request_id=getattr(request.state, "request_id", None),
    )
    db.commit()
    return {
        "otp_sent_simulated": True,
        "delivery_channel": "simulated_local_sms_demo",
        "masked_phone": masked_phone,
        "email": user.email,
        "expires_in_seconds": 300,
        "demo_otp_preview": otp_code,
        "notice_en": (
            "DEMO SIMULATION ONLY: No real SMS or Gmail message was dispatched. "
            "Use the displayed 6-digit demo OTP to verify and access your profile."
        ),
        "notice_hi": (
            "केवल डेमो सिमुलेशन: कोई वास्तविक एसएमएस या ईमेल नहीं भेजा गया है। "
            "अपनी प्रोफ़ाइल खोलने के लिए प्रदर्शित 6-अंकीय डेमो ओटीपी दर्ज करें।"
        ),
    }


@router.post("/otp/verify", response_model=TokenResponse)
def verify_simulated_demo_otp(
    body: DemoOtpVerifyRequest,
    request: Request,
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
):
    """Verify simulated 6-digit OTP, bind masked phone, and open the advocate demo session."""
    user, _ = _resolve_otp_target_user(
        db,
        email=body.email,
        cop_number=body.cop_number,
        phone_number=body.phone_number,
        authorization=authorization,
    )
    now = datetime.now(timezone.utc)
    ip_addr = request.client.host if request.client else None
    masked_phone = mask_phone_number(body.phone_number)

    if (
        not user.otp_code_hash
        or not user.otp_expires_at
        or user.otp_expires_at <= now
        or user.otp_pending_phone != masked_phone
    ):
        raise DBESError(
            status_code=status.HTTP_400_BAD_REQUEST,
            code="otp_expired_or_missing",
            message_en="OTP has expired or was not requested for this phone number.",
        )

    if not constant_time_equals(user.otp_code_hash, sha256_hex(body.otp_code)):
        user.otp_attempts += 1
        if user.otp_attempts >= 5:
            user.otp_code_hash = None
            user.otp_expires_at = None
            user.otp_pending_phone = None
            record_security_event(
                db,
                event_type="otp_lockout_cleared",
                severity="warning",
                user_id=user.id,
                ip_address=ip_addr,
                details={"reason": "max_otp_attempts_exceeded"},
            )
        else:
            record_security_event(
                db,
                event_type="otp_verification_failed",
                severity="info",
                user_id=user.id,
                ip_address=ip_addr,
                details={"attempts": user.otp_attempts},
            )
        db.commit()
        raise DBESError(
            status_code=status.HTTP_401_UNAUTHORIZED,
            code="invalid_otp_code",
            message_en="Invalid 6-digit OTP code.",
            message_hi="अमान्य 6-अंकीय ओटीपी कोड।",
        )

    user.phone_masked = masked_phone
    user.is_verified = True
    user.otp_code_hash = None
    user.otp_expires_at = None
    user.otp_attempts = 0
    user.otp_pending_phone = None
    user.last_login_at = now

    token_resp = _issue_session_tokens(db, user=user, mfa_verified=True, request=request)
    record_audit_event(
        db,
        actor_user_id=user.id,
        actor_role_snapshot="advocate",
        jurisdiction_id=None,
        action="demo_otp_verified",
        target_type="user",
        target_id=user.id,
        payload={"masked_phone": masked_phone},
        ip_address=ip_addr,
        request_id=getattr(request.state, "request_id", None),
    )
    db.commit()
    return token_resp
