"""End-to-end simultaneous 4-application consistency test (Voter -> Scrutiny -> Admin -> Public -> Voter)."""

import hashlib

from app.elections.models import Election
from app.jurisdictions.models import Jurisdiction
from tests.conftest import TEST_ADMIN_PW, TEST_OFFICER_PW, login_helper


def test_four_applications_simultaneous_data_consistency(client, db_session):
    gba = db_session.query(Jurisdiction).filter(Jurisdiction.code == "GBA").one()
    gba_elec = db_session.query(Election).filter(Election.code == "GBA-DEMO-2026").one()

    # 1. APP 1 (DBES VOTER): Register demo advocate, link/verify via simulated OTP, edit profile, upload CoP paper
    reg_payload = {
        "email": "advocate.syncdemo@dbes.demo",
        "phone_number": "+91-90000-55991",
        "password": "SyncVoter#2026Demo",
        "full_name": "Adv. Sync Demo Advocate",
        "full_name_hi": "अधिवक्ता सिंक डेमो",
        "jurisdiction_code": "GBA",
        "bar_enrollment_number": "UP/DEMO/GBA/1991",
        "enrollment_year": 2018,
        "practice_city": "Ghaziabad",
        "preferred_language": "en",
        "acknowledge_fictional_demo": True,
    }
    r_reg = client.post("/api/v1/auth/register", json=reg_payload)
    assert r_reg.status_code == 201, r_reg.text

    # Request & verify simulated demo OTP via phone-only lookup
    r_otp_req = client.post("/api/v1/auth/otp/request", json={"phone_number": "+91-90000-55991"})
    assert r_otp_req.status_code == 200, r_otp_req.text
    otp_code = r_otp_req.json()["demo_otp_preview"]

    r_otp_ver = client.post(
        "/api/v1/auth/otp/verify",
        json={"phone_number": "+91-90000-55991", "otp_code": otp_code},
    )
    assert r_otp_ver.status_code == 200, r_otp_ver.text
    voter_token = r_otp_ver.json()["access_token"]

    r_patch = client.patch(
        "/api/v1/advocates/me",
        headers={"Authorization": f"Bearer {voter_token}"},
        json={
            "practice_city": "Ghaziabad (Live Sync Demo)",
            "cop_number": "COP/DEMO/2026/991",
            "bar_dues_cleared_demo": True,
            "cop_valid_demo": True,
        },
    )
    assert r_patch.status_code == 200, r_patch.text
    sync_adv_id = r_patch.json()["id"]

    paper_bytes = b"FICTIONAL DEMO DOCUMENT ONLY\nCoP: COP/DEMO/2026/991\nAdvocate: Adv. Sync Demo Advocate\n"
    r_doc = client.post(
        "/api/v1/advocates/me/documents",
        headers={"Authorization": f"Bearer {voter_token}"},
        data={"document_type": "cop_certificate", "is_fictional_demo": "true"},
        files={"file": ("fictional_cop_sync.txt", paper_bytes, "text/plain")},
    )
    assert r_doc.status_code == 201, r_doc.text
    doc_id = r_doc.json()["id"]
    assert r_doc.json()["sha256_checksum"] == hashlib.sha256(paper_bytes).hexdigest()

    # 2. APP 3 (DBES SCRUTINY): Sees updated profile + uploaded paper immediately, verifies humanly
    officer_token = login_helper(client, db_session, "scrutiny.gba@dbes.demo", TEST_OFFICER_PW)
    r_list = client.get(
        f"/api/v1/advocates/?jurisdiction_id={gba.id}&search=UP/DEMO/GBA/1991",
        headers={"Authorization": f"Bearer {officer_token}"},
    )
    assert r_list.status_code == 200, r_list.text
    items = r_list.json()["items"]
    assert len(items) == 1
    assert items[0]["practice_city"] == "Ghaziabad (Live Sync Demo)"
    assert items[0]["cop_number"] == "COP/DEMO/2026/991"
    assert any(d["id"] == doc_id for d in items[0]["documents"])

    r_adv_check = client.post(
        f"/api/v1/eligibility/reviews/{sync_adv_id}/run-advisory-check?election_id={gba_elec.id}",
        headers={"Authorization": f"Bearer {officer_token}"},
    )
    assert r_adv_check.status_code == 200
    assert r_adv_check.json()["can_auto_reject"] is False

    r_verify_adv = client.post(
        f"/api/v1/eligibility/reviews/{sync_adv_id}/decide",
        headers={"Authorization": f"Bearer {officer_token}"},
        json={
            "election_id": str(gba_elec.id),
            "verification_status": "verified",
            "eligibility_status": "verified",
            "checklist_state": {"enrollment_checked": True, "cop_checked": True, "dues_verified": True},
            "decision_reason": "Human officer verified CoP paper and bar enrollment across live portals.",
        },
    )
    assert r_verify_adv.status_code == 200, r_verify_adv.text

    # 3. APP 1 (DBES VOTER): Files candidate nomination + confidential complaint now that human verification passed
    r_nom = client.post(
        "/api/v1/nominations/",
        headers={"Authorization": f"Bearer {voter_token}"},
        json={
            "election_id": str(gba_elec.id),
            "post_code": "SYNC_EXEC",
            "post_title_en": "Executive Committee (Live Sync Demo)",
            "post_title_hi": "कार्यकारिणी सदस्य (लाइव सिंक डेमो)",
            "proposer_advocate_ref": "UP/DEMO/GBA/1001",
            "seconder_advocate_ref": "UP/DEMO/GBA/1002",
            "manifesto_summary_en": "Transparent multi-portal demonstration governance workflow.",
            "manifesto_summary_hi": "पारदर्शी बहु-पोर्टल प्रदर्शन कार्यप्रवाह।",
        },
    )
    assert r_nom.status_code == 201, r_nom.text
    nom_id = r_nom.json()["id"]

    r_comp = client.post(
        "/api/v1/complaints/",
        headers={"Authorization": f"Bearer {voter_token}"},
        json={
            "jurisdiction_id": str(gba.id),
            "category": "technical_issue",
            "title": "Sync verification confidential check",
            "description": "Private grievance details must stay isolated from DBES Public Portal.",
            "is_confidential": True,
        },
    )
    assert r_comp.status_code == 201, r_comp.text
    comp_code = r_comp.json()["tracking_code"]

    # 4. APP 3 (DBES SCRUTINY): Accepts nomination so candidate enters DBES Public directory
    r_scr_nom = client.post(
        f"/api/v1/nominations/{nom_id}/scrutiny",
        headers={"Authorization": f"Bearer {officer_token}"},
        json={
            "scrutiny_status": "accepted",
            "scrutiny_reason": "Proposer and seconder enrollment verified by human officer.",
            "ballot_serial_demo": 99,
        },
    )
    assert r_scr_nom.status_code == 200, r_scr_nom.text

    # 5. APP 4 (DBES ADMIN & AUDIT): Publishes notice, inspects complaints & verifies full hash-chained audit trail
    admin_token = login_helper(client, db_session, "admin.gba@dbes.demo", TEST_ADMIN_PW)
    r_notice = client.post(
        f"/api/v1/elections/{gba_elec.id}/notices",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={
            "notice_number": "GBA/SYNC/2026/099",
            "notice_type": "announcement",
            "title_en": "Live Multi-Portal Synchronization Verified (Demo)",
            "title_hi": "लाइव बहु-पोर्टल सिंक्रनाइज़ेशन सत्यापित (डेमो)",
            "body_en": "Fictional announcement visible across Admin, Public, and Voter apps.",
            "body_hi": "प्रशासन, सार्वजनिक और मतदाता ऐप्स में दृश्य काल्पनिक सूचना।",
            "is_published": True,
        },
    )
    assert r_notice.status_code == 201, r_notice.text

    r_admin_comps = client.get(
        f"/api/v1/complaints/?jurisdiction_id={gba.id}",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert r_admin_comps.status_code == 200
    assert any(c["tracking_code"] == comp_code for c in r_admin_comps.json())

    r_audit = client.get(
        f"/api/v1/audit/events?jurisdiction_id={gba.id}&page_size=50",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert r_audit.status_code == 200
    actions = {ev["action"] for ev in r_audit.json()["items"]}
    assert {"nomination_submitted", "nomination_scrutinized", "public_notice_published"}.issubset(actions)

    r_chain = client.get("/api/v1/audit/verify-chain", headers={"Authorization": f"Bearer {admin_token}"})
    assert r_chain.status_code == 200 and r_chain.json()["valid"] is True

    # 6. APP 2 (DBES PUBLIC): Simultaneously reflects accepted candidate & notice while strictly hiding private PII
    r_pub_cand = client.get("/api/v1/public/candidates?jurisdiction_code=GBA")
    assert r_pub_cand.status_code == 200
    assert any("Sync Demo Advocate" in c["display_name_en"] for c in r_pub_cand.json())

    r_pub_not = client.get("/api/v1/public/notices?jurisdiction_code=GBA")
    assert r_pub_not.status_code == 200
    assert any(n["notice_number"] == "GBA/SYNC/2026/099" for n in r_pub_not.json()["items"])

    public_blob = (r_pub_cand.text + r_pub_not.text).lower()
    assert "advocate.syncdemo@dbes.demo" not in public_blob
    assert "55991" not in public_blob
    assert comp_code.lower() not in public_blob

    # 7. APP 1 (DBES VOTER): Profile, nomination & notifications reflect scrutiny/admin decisions live
    r_me_final = client.get("/api/v1/advocates/me", headers={"Authorization": f"Bearer {voter_token}"})
    assert r_me_final.status_code == 200
    assert r_me_final.json()["verification_status"] == "verified"
    assert r_me_final.json()["eligibility_status"] == "verified"

    r_noms_final = client.get("/api/v1/nominations/", headers={"Authorization": f"Bearer {voter_token}"})
    assert r_noms_final.status_code == 200
    assert any(n["id"] == nom_id and n["scrutiny_status"] == "accepted" for n in r_noms_final.json())

    r_notifs = client.get("/api/v1/notifications/", headers={"Authorization": f"Bearer {voter_token}"})
    assert r_notifs.status_code == 200
    assert len(r_notifs.json()) >= 1
