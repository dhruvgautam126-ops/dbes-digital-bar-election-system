"""Jurisdiction isolation (GBA vs BCUP) and RBAC least-privilege tests."""

from app.advocates.models import Advocate
from app.audit.models import SecurityEvent
from app.jurisdictions.models import Jurisdiction
from app.results.models import CertifiedResult
from tests.conftest import TEST_ADMIN_PW, TEST_OFFICER_PW, TEST_VOTER_PW, login_helper


def test_cross_jurisdiction_access_strictly_denied(client, db_session):
    gba_officer_token = login_helper(client, db_session, "scrutiny.gba@dbes.demo", TEST_OFFICER_PW)
    bcup_officer_token = login_helper(client, db_session, "scrutiny.bcup@dbes.demo", TEST_OFFICER_PW)

    gba = db_session.query(Jurisdiction).filter(Jurisdiction.code == "GBA").one()
    bcup = db_session.query(Jurisdiction).filter(Jurisdiction.code == "BCUP").one()
    bcup_adv = db_session.query(Advocate).filter(Advocate.primary_jurisdiction_id == bcup.id).first()
    gba_adv = db_session.query(Advocate).filter(Advocate.primary_jurisdiction_id == gba.id).first()

    # GBA officer tries to list or inspect BCUP advocates -> 403 cross_jurisdiction_denied
    r1 = client.get(
        f"/api/v1/advocates/?jurisdiction_id={bcup.id}",
        headers={"Authorization": f"Bearer {gba_officer_token}"},
    )
    assert r1.status_code == 403
    assert r1.json()["error"]["code"] == "cross_jurisdiction_denied"

    r2 = client.get(
        f"/api/v1/advocates/{bcup_adv.id}",
        headers={"Authorization": f"Bearer {gba_officer_token}"},
    )
    assert r2.status_code == 403

    # BCUP officer tries to inspect GBA advocate -> 403
    r3 = client.get(
        f"/api/v1/advocates/{gba_adv.id}",
        headers={"Authorization": f"Bearer {bcup_officer_token}"},
    )
    assert r3.status_code == 403

    # Verify cross_jurisdiction_denied logged in security_events
    sec_ev = (
        db_session.query(SecurityEvent)
        .filter(SecurityEvent.event_type == "cross_jurisdiction_denied")
        .first()
    )
    assert sec_ev is not None


def test_scrutiny_officer_cannot_certify_results(client, db_session):
    gba_officer_token = login_helper(client, db_session, "scrutiny.gba@dbes.demo", TEST_OFFICER_PW)
    cert = db_session.query(CertifiedResult).first()
    r = client.post(
        f"/api/v1/results/certified/{cert.id}/certify",
        headers={"Authorization": f"Bearer {gba_officer_token}"},
        json={"note": "Attempting unauthorized certification"},
    )
    assert r.status_code == 403


def test_advocate_cannot_access_restricted_admin_or_other_advocate(client, db_session):
    arjun_token = login_helper(client, db_session, "advocate.arjun@dbes.demo", TEST_VOTER_PW)
    nisha_adv = (
        db_session.query(Advocate)
        .filter(Advocate.bar_enrollment_number == "UP/DEMO/BCUP/2001")
        .one()
    )
    r_other = client.get(
        f"/api/v1/advocates/{nisha_adv.id}",
        headers={"Authorization": f"Bearer {arjun_token}"},
    )
    assert r_other.status_code == 403

    r_admin = client.get(
        "/api/v1/admin/system-health",
        headers={"Authorization": f"Bearer {arjun_token}"},
    )
    assert r_admin.status_code == 403

    # GBA admin also cannot access BCUP complaints
    gba_admin_token = login_helper(client, db_session, "admin.gba@dbes.demo", TEST_ADMIN_PW)
    bcup = db_session.query(Jurisdiction).filter(Jurisdiction.code == "BCUP").one()
    r_comp = client.get(
        f"/api/v1/complaints/?jurisdiction_id={bcup.id}",
        headers={"Authorization": f"Bearer {gba_admin_token}"},
    )
    assert r_comp.status_code == 403
