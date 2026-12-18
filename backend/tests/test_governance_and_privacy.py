"""Governance, append-only audit DB trigger, appeals, corrections, and public privacy tests."""

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app.admin.models import CorrectionRequest
from app.advocates.models import Advocate
from app.elections.models import Election
from app.jurisdictions.models import Jurisdiction
from tests.conftest import TEST_ADMIN_PW, TEST_OFFICER_PW, TEST_VOTER_PW, login_helper


def test_audit_events_immutable_at_db_and_api_levels(client, db_session):
    admin_token = login_helper(client, db_session, "superadmin@dbes.demo", TEST_ADMIN_PW)

    # Hash chain verification succeeds
    r_verify = client.get(
        "/api/v1/audit/verify-chain",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert r_verify.status_code == 200
    assert r_verify.json()["valid"] is True
    assert r_verify.json()["total_events"] >= 1

    # Direct DB UPDATE/DELETE rejected by PostgreSQL trigger
    with pytest.raises(DBAPIError):
        db_session.execute(text("UPDATE audit_events SET action = 'tampered' WHERE sequence_no = 1"))
        db_session.commit()
    db_session.rollback()

    with pytest.raises(DBAPIError):
        db_session.execute(text("DELETE FROM audit_events WHERE sequence_no = 1"))
        db_session.commit()
    db_session.rollback()


def test_invalid_advocate_references_rejected_in_nomination(client, db_session):
    arjun_token = login_helper(client, db_session, "advocate.arjun@dbes.demo", TEST_VOTER_PW)
    gba = db_session.query(Jurisdiction).filter(Jurisdiction.code == "GBA").one()
    gba_elec = db_session.query(Election).filter(Election.code == "GBA-DEMO-2026").one()

    r_bad_ref = client.post(
        "/api/v1/nominations/",
        headers={"Authorization": f"Bearer {arjun_token}"},
        json={
            "election_id": str(gba_elec.id),
            "post_code": "TREASURER",
            "post_title_en": "Treasurer",
            "post_title_hi": "कोषाध्यक्ष",
            "proposer_advocate_ref": "UP/NONEXISTENT/9999",
            "seconder_advocate_ref": "UP/DEMO/GBA/1002",
            "manifesto_summary_en": "Test invalid proposer reference",
            "manifesto_summary_hi": "अमान्य प्रस्तावक संदर्भ परीक्षण",
        },
    )
    assert r_bad_ref.status_code == 422
    assert r_bad_ref.json()["error"]["code"] == "invalid_advocate_reference"

    # Cross-jurisdiction reference also rejected
    r_cross_ref = client.post(
        "/api/v1/nominations/",
        headers={"Authorization": f"Bearer {arjun_token}"},
        json={
            "election_id": str(gba_elec.id),
            "post_code": "TREASURER",
            "post_title_en": "Treasurer",
            "post_title_hi": "कोषाध्यक्ष",
            "proposer_advocate_ref": "UP/DEMO/BCUP/2001",
            "seconder_advocate_ref": "UP/DEMO/GBA/1002",
            "manifesto_summary_en": "Test cross jurisdiction proposer",
            "manifesto_summary_hi": "अन्य क्षेत्राधिकार प्रस्तावक परीक्षण",
        },
    )
    assert r_cross_ref.status_code == 422


def test_appeals_preserve_previous_decision_and_corrections_require_dual_control(client, db_session):
    kavita_token = login_helper(client, db_session, "advocate.kavita@dbes.demo", TEST_VOTER_PW)
    kavita_adv = db_session.query(Advocate).filter(Advocate.bar_enrollment_number == "UP/DEMO/GBA/1004").one()
    gba = db_session.query(Jurisdiction).filter(Jurisdiction.code == "GBA").one()

    # Submit appeal on Kavita's verification status
    r_app = client.post(
        "/api/v1/appeals/",
        headers={"Authorization": f"Bearer {kavita_token}"},
        json={
            "source_decision_type": "verification",
            "source_decision_id": str(kavita_adv.id),
            "grounds": "Submitted updated CoP receipt for demo review.",
            "evidence_reference": "DEMO-KAVITA-APP-01",
        },
    )
    assert r_app.status_code == 201
    snap = r_app.json()["previous_decision_snapshot"]
    assert snap["advocate_verification_status"] == "additional_info_required"

    # Correction separation of duties: requesting officer CANNOT approve own request
    gba_admin_token = login_helper(client, db_session, "admin.gba@dbes.demo", TEST_ADMIN_PW)
    super_token = login_helper(client, db_session, "superadmin@dbes.demo", TEST_ADMIN_PW)

    r_corr = client.post(
        "/api/v1/admin/corrections",
        headers={"Authorization": f"Bearer {gba_admin_token}"},
        json={
            "jurisdiction_id": str(gba.id),
            "target_table": "advocates",
            "target_id": str(kavita_adv.id),
            "field_name": "practice_city",
            "previous_value": {"value": "Ghaziabad"},
            "corrected_value": {"value": "Ghaziabad (Vasundhara Demo)"},
            "reason": "Correcting demo practice locality based on bar chamber receipt.",
            "evidence_reference": "GBA-EVIDENCE-2026-44",
        },
    )
    assert r_corr.status_code == 201
    corr_id = r_corr.json()["id"]

    # Same admin tries to self-approve -> 403 separation_of_duties_violation
    r_self = client.post(
        f"/api/v1/admin/corrections/{corr_id}/decide",
        headers={"Authorization": f"Bearer {gba_admin_token}"},
        json={"decision": "approved", "approval_comment": "Self approval test"},
    )
    assert r_self.status_code == 403
    assert r_self.json()["error"]["code"] == "separation_of_duties_violation"

    # Different authorized officer approves -> succeeds and preserves previous_value
    r_other = client.post(
        f"/api/v1/admin/corrections/{corr_id}/decide",
        headers={"Authorization": f"Bearer {super_token}"},
        json={"decision": "approved", "approval_comment": "Verified supporting evidence."},
    )
    assert r_other.status_code == 200
    assert r_other.json()["previous_value"] == {"value": "Ghaziabad"}
    assert r_other.json()["corrected_value"] == {"value": "Ghaziabad (Vasundhara Demo)"}


def test_public_endpoints_privacy_and_ruleset_boundaries(client, db_session):
    r_ov = client.get("/api/v1/public/overview")
    assert r_ov.status_code == 200
    assert r_ov.json()["demo_mode"] is True

    # Ensure no emails, private documents, or confidential complaint strings appear in public APIs
    for path in (
        "/api/v1/public/overview",
        "/api/v1/public/elections",
        "/api/v1/public/notices",
        "/api/v1/public/candidates",
        "/api/v1/public/results",
    ):
        resp = client.get(path)
        assert resp.status_code == 200
        raw_text = resp.text.lower()
        assert "@dbes.demo" not in raw_text
        assert "internal_notes_restricted" not in raw_text
        assert "cmp-gba-" not in raw_text
        assert "cmp-bcup-" not in raw_text

    # GBA public voter roll allowed (masked enrollment ref, no emails), BCUP restricted!
    gba_elec = db_session.query(Election).filter(Election.code == "GBA-DEMO-2026").one()
    bcup_elec = db_session.query(Election).filter(Election.code == "BCUP-DEMO-2026").one()

    r_gba_roll = client.get(f"/api/v1/public/voter-roll/{gba_elec.id}")
    assert r_gba_roll.status_code == 200
    assert r_gba_roll.json()["roll_published"] is True
    assert len(r_gba_roll.json()["items"]) >= 1
    assert "****" in r_gba_roll.json()["items"][0]["masked_enrollment_ref"]
    assert "@dbes.demo" not in r_gba_roll.text

    r_bcup_roll = client.get(f"/api/v1/public/voter-roll/{bcup_elec.id}")
    assert r_bcup_roll.status_code == 200
    assert r_bcup_roll.json()["roll_published"] is False
    assert r_bcup_roll.json()["items"] == []


def test_human_eligibility_decision_and_reports_export(client, db_session):
    gba_officer_token = login_helper(client, db_session, "scrutiny.gba@dbes.demo", TEST_OFFICER_PW)
    rohit_adv = db_session.query(Advocate).filter(Advocate.bar_enrollment_number == "UP/DEMO/GBA/1003").one()
    gba_elec = db_session.query(Election).filter(Election.code == "GBA-DEMO-2026").one()

    r_adv_check = client.post(
        f"/api/v1/eligibility/reviews/{rohit_adv.id}/run-advisory-check?election_id={gba_elec.id}",
        headers={"Authorization": f"Bearer {gba_officer_token}"},
    )
    assert r_adv_check.status_code == 200
    assert r_adv_check.json()["can_auto_reject"] is False

    r_decide = client.post(
        f"/api/v1/eligibility/reviews/{rohit_adv.id}/decide",
        headers={"Authorization": f"Bearer {gba_officer_token}"},
        json={
            "election_id": str(gba_elec.id),
            "verification_status": "verified",
            "eligibility_status": "verified",
            "checklist_state": {"enrollment_checked": True, "dues_verified": True},
            "decision_reason": "Officer verified physical demo dues receipt during scrutiny.",
        },
    )
    assert r_decide.status_code == 200
    assert r_decide.json()["is_human_verified"] is True

    # CSV and PDF export checks
    r_csv = client.get(
        f"/api/v1/reporting/scrutiny.csv?jurisdiction_id={rohit_adv.primary_jurisdiction_id}",
        headers={"Authorization": f"Bearer {gba_officer_token}"},
    )
    assert r_csv.status_code == 200
    assert "UP/DEMO/GBA/1003" in r_csv.text

    r_pdf = client.get(
        f"/api/v1/reporting/scrutiny.pdf?jurisdiction_id={rohit_adv.primary_jurisdiction_id}",
        headers={"Authorization": f"Bearer {gba_officer_token}"},
    )
    assert r_pdf.status_code == 200
    assert r_pdf.content.startswith(b"%PDF")
