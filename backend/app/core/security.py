"""Cryptographic primitives: Argon2id password hashing, JWT, TOTP MFA, and masking."""

from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import re
import secrets
from typing import Any
import uuid

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
import jwt
import pyotp

from app.config import get_settings

_PASSWORD_HASHER = PasswordHasher(
    time_cost=2,
    memory_cost=65536,
    parallelism=2,
    hash_len=32,
    salt_len=16,
)

_CONTROL_CHAR_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def hash_password(plain_password: str) -> str:
    """Hash a password with Argon2id."""
    return _PASSWORD_HASHER.hash(plain_password)


def verify_password(plain_password: str, password_hash: str) -> bool:
    """Verify a password against an Argon2id hash."""
    try:
        return _PASSWORD_HASHER.verify(password_hash, plain_password)
    except (VerifyMismatchError, Exception):
        return False


def sha256_hex(value: str | bytes) -> str:
    """Return lowercase SHA-256 hex digest."""
    raw = value.encode("utf-8") if isinstance(value, str) else value
    return hashlib.sha256(raw).hexdigest()


def generate_token_pair_secret() -> str:
    """Generate a high-entropy opaque token for sessions or password resets."""
    return secrets.token_urlsafe(48)


def create_access_token(
    *,
    user_id: uuid.UUID,
    session_id: uuid.UUID,
    mfa_verified: bool,
    roles: list[str],
    expires_minutes: int | None = None,
) -> tuple[str, datetime]:
    """Create a short-lived signed JWT access token."""
    settings = get_settings()
    now = datetime.now(timezone.utc)
    delta = timedelta(minutes=expires_minutes or settings.dbes_access_token_expire_minutes)
    exp = now + delta
    payload: dict[str, Any] = {
        "sub": str(user_id),
        "sid": str(session_id),
        "mfa": mfa_verified,
        "roles": roles,
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
        "jti": str(uuid.uuid4()),
        "typ": "access",
    }
    token = jwt.encode(payload, settings.dbes_jwt_secret_key, algorithm=settings.dbes_jwt_algorithm)
    return token, exp


def decode_access_token(token: str) -> dict[str, Any]:
    """Decode and validate a signed JWT access token."""
    settings = get_settings()
    return jwt.decode(
        token,
        settings.dbes_jwt_secret_key,
        algorithms=[settings.dbes_jwt_algorithm],
        options={"require": ["sub", "sid", "exp", "typ"]},
    )


def generate_totp_secret() -> str:
    """Generate a Base32 TOTP secret for officer/admin MFA enrollment."""
    return pyotp.random_base32()


def get_totp_provisioning_uri(secret: str, account_email: str) -> str:
    settings = get_settings()
    return pyotp.TOTP(secret).provisioning_uri(name=account_email, issuer_name=settings.dbes_mfa_issuer)


def verify_totp_code(secret: str, code: str) -> bool:
    """Verify a 6-digit TOTP code allowing +/- 1 time window for minor clock skew."""
    cleaned = code.strip().replace(" ", "")
    if not cleaned.isdigit() or len(cleaned) != 6:
        return False
    return bool(pyotp.TOTP(secret).verify(cleaned, valid_window=1))


def sanitize_text(value: str | None) -> str | None:
    """Strip unsafe ASCII control characters while preserving Hindi/English Unicode text."""
    if value is None:
        return None
    return _CONTROL_CHAR_RE.sub("", value).strip()


def mask_enrollment_ref(enrollment_number: str) -> str:
    """Mask an enrollment number for public roll transparency without full raw ID exposure."""
    cleaned = enrollment_number.strip()
    if len(cleaned) <= 5:
        return "*" * len(cleaned)
    return f"{cleaned[:4]}****{cleaned[-3:]}"


def mask_phone_number(phone: str) -> str:
    """Normalize (stripping optional leading +91/0) and mask keeping only trailing 4 digits."""
    digits = "".join(ch for ch in phone if ch.isdigit())
    if len(digits) == 12 and digits.startswith("91"):
        digits = digits[2:]
    elif len(digits) == 11 and digits.startswith("0"):
        digits = digits[1:]
    if len(digits) <= 4:
        return "*" * len(digits)
    return f"{'*' * (len(digits) - 4)}{digits[-4:]}"


def constant_time_equals(a: str, b: str) -> bool:
    return hmac.compare_digest(a.encode("utf-8"), b.encode("utf-8"))
