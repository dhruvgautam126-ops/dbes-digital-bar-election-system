"""Tests for 7-seat x 4-candidate x 4,000-voter-per-seat simulation module & invariants."""

from app.candidates.models import Candidate
from app.elections.models import Election
from app.simulations.models import SimulationInteractiveEvent, SimulationScenario
from tests.conftest import TEST_ADMIN_PW, TEST_VOTER_PW, login_helper


def test_seven_seat_simulation_structure_and_privacy(client, db_session):
    r_sim = client.get("/api/v1/simulations/7-seats")
    assert r_sim.status_code == 200, r_sim.text
    data = r_sim.json()

    assert data["demo_mode"] is True
    assert data["live_voting_enabled"] is False
    assert data["seats_count"] == 7
    assert data["candidates_per_seat"] == 4
    assert data["voters_per_seat"] == 4000
    assert data["total_target_voters"] == 28000
    assert data["total_simulated_cast"] == 28000
    assert len(data["seats"]) == 7

    for idx, seat in enumerate(data["seats"], start=1):
        assert seat["post_code"] == f"SEAT-{idx}"
        assert seat["voters_target"] == 4000
        assert seat["simulated_cast"] == 4000
        assert len(seat["candidates"]) == 4

    # Privacy guarantee: no internal accounts or advocate PII leaked
    blob = r_sim.text.lower()
    assert "@dbes.demo" not in blob
    assert "@simulation.invalid" not in blob
    assert "password_hash" not in blob

    # 28 approved candidates exist for GBA-SIM-7SEATS-2026
    sim_elec = db_session.query(Election).filter(Election.code == "GBA-SIM-7SEATS-2026").one()
    cands_count = (
        db_session.query(Candidate)
        .filter(Candidate.election_id == sim_elec.id, Candidate.status == "approved")
        .count()
    )
    assert cands_count == 28


def test_interactive_seven_seat_simulator_reset_cohort_and_pass(client, db_session):
    # Unauthenticated interactive mutation must fail with 401
    r_unauth = client.post(
        "/api/v1/simulations/7-seats/interactive",
        json={"action": "reset_zero"},
    )
    assert r_unauth.status_code == 401

    voter_token = login_helper(client, db_session, "advocate.arjun@dbes.demo", TEST_VOTER_PW)

    # 1. Reset sandbox to 0
    r_reset = client.post(
        "/api/v1/simulations/7-seats/interactive",
        headers={"Authorization": f"Bearer {voter_token}"},
        json={"action": "reset_zero"},
    )
    assert r_reset.status_code == 200, r_reset.text
    assert r_reset.json()["simulation"]["total_simulated_cast"] == 0

    # 2. Advocate submits 1 interactive pass across all 7 seats (pick #1 candidate per seat)
    seats = r_reset.json()["simulation"]["seats"]
    selections = [
        {"seat_code": s["post_code"], "candidate_id": s["candidates"][0]["candidate_id"]}
        for s in seats
    ]
    r_pass = client.post(
        "/api/v1/simulations/7-seats/interactive",
        headers={"Authorization": f"Bearer {voter_token}"},
        json={"action": "my_pass", "selections": selections},
    )
    assert r_pass.status_code == 200, r_pass.text
    assert r_pass.json()["applied_count"] == 7
    assert r_pass.json()["simulation"]["total_simulated_cast"] == 7

    # 3. Fill remaining voters across all 7 seats -> exact 4,000 per seat = 28,000 total
    r_fill = client.post(
        "/api/v1/simulations/7-seats/interactive",
        headers={"Authorization": f"Bearer {voter_token}"},
        json={"action": "simulate_cohort", "seat_code": "ALL", "batch_count": 4000},
    )
    assert r_fill.status_code == 200, r_fill.text
    sim_after = r_fill.json()["simulation"]
    assert sim_after["total_simulated_cast"] == 28000
    for s in sim_after["seats"]:
        assert s["simulated_cast"] == 4000

    # Verify DB interactive event log & audit event created
    ev_count = db_session.query(SimulationInteractiveEvent).count()
    assert ev_count >= 7

    # Admin can sync benchmark summary without breaking tally run
    admin_token = login_helper(client, db_session, "admin.gba@dbes.demo", TEST_ADMIN_PW)
    r_sync = client.post(
        "/api/v1/simulations/7-seats/benchmark-sync",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"benchmark_summary": {"status": "verified_passed", "total_selections_recorded": 28000}},
    )
    assert r_sync.status_code == 200
    assert r_sync.json()["benchmark_summary"]["total_selections_recorded"] == 28000
    assert db_session.query(SimulationScenario).count() == 1
