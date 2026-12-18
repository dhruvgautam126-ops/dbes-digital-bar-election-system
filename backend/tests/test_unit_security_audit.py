"""Unit tests for cryptographic primitives, audit hashing, and advisory-only scrutiny checks."""

from datetime import datetime, timezone
import uuid

from app.core.audit_chain import GENESIS_HASH, compute_audit_event_hash
from app.core.security import (
    create_access_token,
    decode_access_token,
    generate_totp_secret,
    hash_password,
    mask_enrollment_ref,
    sanitize_text,
    verify_password,
    verify_totp_code,
)
from app.eligibility.service import compute_advisory_flags
from app.advocates.models import Advocate
from app.jurisdictions.models import ElectionRuleset
import pyotp


def test_argon2id_password_hashing():
    hashed = hash_password("StrongTestPass!2026")
    assert hashed.startswith("$argon2")
    assert verify_password("StrongTestPass!2026", hashed) is True
    assert verify_password("WrongPassword", hashed) is False


def test_jwt_and_totp_verification():
    uid = uuid.uuid4()
    sid = uuid.uuid4()
    token, _ = create_access_token(user_id=uid, session_id=sid, mfa_verified=True, roles=["advocate"])
    payload = decode_access_token(token)
    assert payload["sub"] == str(uid)
    assert payload["sid"] == str(sid)
    assert payload["mfa"] is True

    secret = generate_totp_secret()
    valid_code = pyotp.TOTP(secret).now()
    assert verify_totp_code(secret, valid_code) is True
    assert verify_totp_code(secret, "000000") is False or valid_code == "000000"


def test_masking_sanitization_and_audit_hash_determinism():
    assert mask_enrollment_ref("UP/DEMO/GBA/1001") == "UP/D****001"
    assert sanitize_text("Hello\x00World\x07!") == "HelloWorld!"

    ts = datetime(2026, 12, 18, 10, 0, tzinfo=timezone.utc)
    h1 = compute_audit_event_hash(
        prev_hash=GENESIS_HASH,
        created_at=ts,
        actor_user_id=None,
        jurisdiction_id=None,
        action="test_action",
        target_type="advocate",
        target_id="123",
        payload={"b": 2, "a": 1},
    )
    h2 = compute_audit_event_hash(
        prev_hash=GENESIS_HASH,
        created_at=ts,
        actor_user_id=None,
        jurisdiction_id=None,
        action="test_action",
        target_type="advocate",
        target_id="123",
        payload={"a": 1, "b": 2},
    )
    assert h1 == h2
    assert len(h1) == 64


def test_advisory_flags_never_auto_reject(db_session):
    adv = db_session.query(Advocate).filter(Advocate.bar_enrollment_number == "UP/DEMO/GBA/1004").one()
    ruleset = db_session.query(ElectionRuleset).filter(ElectionRuleset.jurisdiction_id == adv.primary_jurisdiction_id).one()
    prior_status = adv.eligibility_status
    flags = compute_advisory_flags(db_session, advocate=adv, ruleset=ruleset)
    assert len(flags) >= 1
    assert all(flag["advisory_only"] is True for flag in flags)
    # Advisory check must never mutate advocate status on its own
    assert adv.eligibility_status == prior_status
