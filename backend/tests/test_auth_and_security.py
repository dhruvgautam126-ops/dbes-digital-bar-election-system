"""Authentication, MFA, session revocation, throttling, and scope guard tests."""

import secrets

from app.audit.models import SecurityEvent
from app.auth.models import User
from app.core.security import generate_token_pair_secret, sha256_hex
import pyotp
from tests.conftest import TEST_OFFICER_PW, TEST_VOTER_PW, login_helper


def test_health_and_live_voting_prohibition(client):
    r_health = client.get("/api/v1/health")
    assert r_health.status_code == 200
    assert r_health.json()["demo_mode"] is True
    assert r_health.json()["live_voting_enabled"] is False
    assert r_health.headers["X-Content-Type-Options"] == "nosniff"
    assert r_health.headers["X-Frame-Options"] == "DENY"

    r_ready = client.get("/api/v1/health/ready")
    assert r_ready.status_code == 200
    assert r_ready.json()["database_ok"] is True

    for forbidden in ("/api/v1/vote", "/api/v1/cast-ballot", "/api/v1/ballots"):
        r = client.post(forbidden, json={})
        assert r.status_code == 404
        assert r.json()["error"]["code"] == "out_of_scope_live_voting_prohibited"


def test_unauthorized_access_blocked(client):
    for endpoint in (
        "/api/v1/advocates/",
        "/api/v1/scrutiny/dashboard",
        "/api/v1/audit/events",
        "/api/v1/admin/system-health",
        "/api/v1/users/officers",
    ):
        r = client.get(endpoint)
        assert r.status_code == 401


def test_advocate_registration_document_upload_and_session_lifecycle(client):
    unique = secrets.token_hex(4)
    reg_payload = {
        "email": f"new.advocate.{unique}@dbes.demo",
        "password": "AdvocatePass!2026",
        "full_name": "Adv. New Test Demo",
        "full_name_hi": "अधिवक्ता न्यू टेस्ट डेमो",
        "jurisdiction_code": "GBA",
        "bar_enrollment_number": f"UP/DEMO/TEST/{unique.upper()}",
        "cop_number": f"COP/TEST/{unique}",
        "enrollment_year": 2020,
        "practice_city": "Ghaziabad",
        "acknowledge_fictional_demo": True,
    }
    r_reg = client.post("/api/v1/auth/register", json=reg_payload)
    assert r_reg.status_code == 201, r_reg.text
    data = r_reg.json()
    access = data["access_token"]
    refresh = data["refresh_token"]

    # Profile and 6-state status check
    r_me = client.get("/api/v1/advocates/me", headers={"Authorization": f"Bearer {access}"})
    assert r_me.status_code == 200
    assert r_me.json()["verification_status"] == "submitted"
    assert r_me.json()["is_demo_record"] is True

    # Fictional demo document upload
    r_doc = client.post(
        "/api/v1/advocates/me/documents",
        headers={"Authorization": f"Bearer {access}"},
        data={"document_type": "enrollment_certificate", "is_fictional_demo": "true"},
        files={"file": ("demo_cert.txt", b"FICTIONAL DEMO CERT CONTENT", "text/plain")},
    )
    assert r_doc.status_code == 201, r_doc.text
    assert r_doc.json()["is_fictional_demo"] is True

    # Refresh token rotation
    r_ref = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh})
    assert r_ref.status_code == 200
    new_access = r_ref.json()["access_token"]

    # Logout revokes session immediately
    r_out = client.post("/api/v1/auth/logout", headers={"Authorization": f"Bearer {new_access}"})
    assert r_out.status_code == 200
    r_after = client.get("/api/v1/advocates/me", headers={"Authorization": f"Bearer {new_access}"})
    assert r_after.status_code == 401


def test_mfa_challenge_flow_for_restricted_officer(client, db_session):
    r_step1 = client.post(
        "/api/v1/auth/login",
        json={"email": "scrutiny.gba@dbes.demo", "password": TEST_OFFICER_PW},
    )
    assert r_step1.status_code == 200
    body1 = r_step1.json()
    assert body1["mfa_required"] is True
    challenge = body1["challenge_token"]

    officer = db_session.query(User).filter(User.email == "scrutiny.gba@dbes.demo").one()
    code = pyotp.TOTP(officer.mfa_secret_encrypted).now()
    r_step2 = client.post(
        "/api/v1/auth/mfa/verify",
        json={"challenge_token": challenge, "totp_code": code},
    )
    assert r_step2.status_code == 200
    assert r_step2.json()["access_token"]


def test_login_throttling_and_password_recovery(client, db_session):
    email = f"throttle.{secrets.token_hex(3)}@dbes.demo"
    r_reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "LockoutPass!2026",
            "full_name": "Throttle Demo Advocate",
            "jurisdiction_code": "BCUP",
            "bar_enrollment_number": f"UP/DEMO/THR/{secrets.token_hex(3).upper()}",
            "enrollment_year": 2019,
            "practice_city": "Lucknow",
            "acknowledge_fictional_demo": True,
        },
    )
    assert r_reg.status_code == 201

    for _ in range(5):
        r_bad = client.post("/api/v1/auth/login", json={"email": email, "password": "WrongPassword1!"})
        assert r_bad.status_code == 401

    r_locked = client.post("/api/v1/auth/login", json={"email": email, "password": "LockoutPass!2026"})
    assert r_locked.status_code == 423

    # Verify security event logged
    user = db_session.query(User).filter(User.email == email).one()
    lock_ev = (
        db_session.query(SecurityEvent)
        .filter(SecurityEvent.user_id == user.id, SecurityEvent.event_type == "account_locked")
        .first()
    )
    assert lock_ev is not None

    # Password recovery flow clears lockout
    r_rec = client.post("/api/v1/auth/password-recovery/request", json={"email": email})
    assert r_rec.status_code == 200
    raw_reset = generate_token_pair_secret()
    user.password_reset_token_hash = sha256_hex(raw_reset)
    db_session.commit()

    r_conf = client.post(
        "/api/v1/auth/password-recovery/confirm",
        json={"email": email, "reset_token": raw_reset, "new_password": "RecoveredPass!2026"},
    )
    assert r_conf.status_code == 200

    token = login_helper(client, db_session, email, "RecoveredPass!2026")
    assert token


def test_simulated_demo_otp_profile_edit_and_document_download(client, db_session):
    # 1. Request simulated demo OTP for Arjun via email + CoP + phone number
    r_req = client.post(
        "/api/v1/auth/otp/request",
        json={
            "email": "advocate.arjun@dbes.demo",
            "cop_number": "COP/DEMO/2014/101",
            "phone_number": "+91-90000-11001",
        },
    )
    assert r_req.status_code == 200, r_req.text
    otp_code = r_req.json()["demo_otp_preview"]
    assert len(otp_code) == 6
    assert r_req.json()["otp_sent_simulated"] is True

    # 2. Wrong OTP is rejected with 401
    r_bad = client.post(
        "/api/v1/auth/otp/verify",
        json={
            "email": "advocate.arjun@dbes.demo",
            "phone_number": "+91-90000-11001",
            "otp_code": "000000" if otp_code != "000000" else "111111",
        },
    )
    assert r_bad.status_code == 401

    # 3. Valid OTP opens full profile session & masks phone
    r_ver = client.post(
        "/api/v1/auth/otp/verify",
        json={
            "email": "advocate.arjun@dbes.demo",
            "phone_number": "+91-90000-11001",
            "otp_code": otp_code,
        },
    )
    assert r_ver.status_code == 200, r_ver.text
    token = r_ver.json()["access_token"]

    # 4. Advocate updates profile & checks document vault download
    r_patch = client.patch(
        "/api/v1/advocates/me",
        headers={"Authorization": f"Bearer {token}"},
        json={"practice_city": "Ghaziabad (Kavi Nagar Demo)"},
    )
    assert r_patch.status_code == 200
    assert r_patch.json()["phone_masked"].endswith("1001")
    docs = r_patch.json()["documents"]
    assert len(docs) >= 1

    doc_id = docs[0]["id"]
    r_dl = client.get(
        f"/api/v1/advocates/documents/{doc_id}/download",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert r_dl.status_code == 200
    assert b"FICTIONAL DEMO DOCUMENT ONLY" in r_dl.content

    # 4b. Phone-only OTP lookup (without email/CoP) and Bar Enrollment ref lookup both work
    r_phone_only = client.post(
        "/api/v1/auth/otp/request",
        json={"phone_number": "+91-90000-11001"},
    )
    assert r_phone_only.status_code == 200, r_phone_only.text
    assert r_phone_only.json()["email"] == "advocate.arjun@dbes.demo"

    r_enroll_ref = client.post(
        "/api/v1/auth/otp/request",
        json={"cop_number": "UP/DEMO/GBA/1001", "phone_number": "+91-90000-11001"},
    )
    assert r_enroll_ref.status_code == 200, r_enroll_ref.text
    assert r_enroll_ref.json()["email"] == "advocate.arjun@dbes.demo"

    # 5. Another advocate cannot download Arjun's private demo paper
    nisha_token = login_helper(client, db_session, "advocate.nisha@dbes.demo", TEST_VOTER_PW)
    r_other_dl = client.get(
        f"/api/v1/advocates/documents/{doc_id}/download",
        headers={"Authorization": f"Bearer {nisha_token}"},
    )
    assert r_other_dl.status_code == 403

    # 6. Restricted officer account cannot bypass TOTP MFA via simulated OTP
    r_off_otp = client.post(
        "/api/v1/auth/otp/request",
        json={"email": "scrutiny.gba@dbes.demo", "phone_number": "+91-90000-99999"},
    )
    assert r_off_otp.status_code == 403
