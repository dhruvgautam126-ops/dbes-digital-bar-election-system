"""Fictional 7-seat x 4-candidate x 4,000-voter-per-seat simulation service and seeder."""

from datetime import datetime, timedelta, timezone
import hashlib
import random
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.advocates.models import Advocate
from app.auth.models import User
from app.candidates.models import Candidate
from app.core.security import hash_password, mask_enrollment_ref
from app.elections.models import Election, ElectoralRollEntry
from app.jurisdictions.models import ElectionRuleset, Jurisdiction
from app.results.models import TallyRun
from app.simulations.models import SimulationInteractiveEvent, SimulationScenario
from app.users.models import Role, UserRoleAssignment

SIM_ELECTION_CODE = "GBA-SIM-7SEATS-2026"
SIM_SCENARIO_CODE = "GBA-SIM-7SEATS-2026"
DEFAULT_VOTERS_PER_SEAT = 4000

# 7 seats x 4 standing candidates each = 28 fictional demonstration candidates
SEAT_SPECIFICATIONS = [
    {
        "seat_no": 1,
        "post_code": "SEAT-1",
        "post_title_en": "Seat 1 — President",
        "post_title_hi": "सीट 1 — अध्यक्ष",
        "candidates": [
            ("Adv. Arvind Pratap Singh", "अधिवक्ता अरविंद प्रताप सिंह", "Bar governance modernization and digital chamber records."),
            ("Adv. Shalini Deshmukh", "अधिवक्ता शालिनी देशमुख", "Transparent welfare fund disbursement and library upgrades."),
            ("Adv. Rakeshwar Mishra", "अधिवक्ता राकेश्वर मिश्र", "District court parking, sanitation, and medical camp expansion."),
            ("Adv. Farhan Siddiqui", "अधिवक्ता फरहान सिद्दीकी", "Young advocate stipend program and weekly legal workshops."),
        ],
    },
    {
        "seat_no": 2,
        "post_code": "SEAT-2",
        "post_title_en": "Seat 2 — Senior Vice President",
        "post_title_hi": "सीट 2 — वरिष्ठ उपाध्यक्ष",
        "candidates": [
            ("Adv. Devendra Kaushik", "अधिवक्ता देवेंद्र कौशिक", "Bench-bar coordination committees and timely grievance hearings."),
            ("Adv. Vandana Tiwari", "अधिवक्ता वंदना तिवारी", "Women advocates common room and crèche facility expansion."),
            ("Adv. Harish Chander Gupta", "अधिवक्ता हरीश चंद्र गुप्ता", "Solar backup and high-speed Wi-Fi across all court wings."),
            ("Adv. Meera Krishnan", "अधिवक्ता मीरा कृष्णन", "Annual bar health insurance and emergency relief trust."),
        ],
    },
    {
        "seat_no": 3,
        "post_code": "SEAT-3",
        "post_title_en": "Seat 3 — Vice President",
        "post_title_hi": "सीट 3 — उपाध्यक्ष",
        "candidates": [
            ("Adv. Saurabh Verma", "अधिवक्ता सौरभ वर्मा", "Automated cause-list displays and waiting hall seating."),
            ("Adv. Geeta Chauhan", "अधिवक्ता गीता चौहान", "Accessible ramp pathways and senior advocate helpdesks."),
            ("Adv. Mukesh Rawat", "अधिवक्ता मुकेश रावत", "Streamlined chamber maintenance and clean drinking water stations."),
            ("Adv. Pooja Khanna", "अधिवक्ता पूजा खन्ना", "Mentorship pairing between senior counsel and new entrants."),
        ],
    },
    {
        "seat_no": 4,
        "post_code": "SEAT-4",
        "post_title_en": "Seat 4 — General Secretary",
        "post_title_hi": "सीट 4 — महासचिव",
        "candidates": [
            ("Adv. Vikramaditya Joshi", "अधिवक्ता विक्रमादित्य जोशी", "Open quarterly balance sheets and paperless office notices."),
            ("Adv. Ananya Kulkarni", "अधिवक्ता अनन्या कुलकर्णी", "CoP renewal assistance camp and single-window desk."),
            ("Adv. Jitendra Tomar", "अधिवक्ता जितेंद्र तोमर", "Fast-track bar ID card issuance and dues reconciliation."),
            ("Adv. Neha Chaturvedi", "अधिवक्ता नेहा चतुर्वेदी", "Digitized archives, e-library subscriptions, and open audits."),
        ],
    },
    {
        "seat_no": 5,
        "post_code": "SEAT-5",
        "post_title_en": "Seat 5 — Joint Secretary",
        "post_title_hi": "सीट 5 — संयुक्त सचिव",
        "candidates": [
            ("Adv. Naveen Tyagi", "अधिवक्ता नवीन त्यागी", "Centralized notice board sync across mobile and portal apps."),
            ("Adv. Ritu Bhardwaj", "अधिवक्ता रितु भारद्वाज", "Mediation center coordination and ADR seminar calendar."),
            ("Adv. Sameer Qureshi", "अधिवक्ता समीर कुरैशी", "Helpdesk counters for stamp and filing queue management."),
            ("Adv. Kavya Saxena", "अधिवक्ता काव्या सक्सेना", "Quarterly clean campus drives and bar canteen hygiene checks."),
        ],
    },
    {
        "seat_no": 6,
        "post_code": "SEAT-6",
        "post_title_en": "Seat 6 — Treasurer",
        "post_title_hi": "सीट 6 — कोषाध्यक्ष",
        "candidates": [
            ("Adv. Rajeev Garg", "अधिवक्ता राजीव गर्ग", "Monthly bank reconciliation summaries published for members."),
            ("Adv. Swati Bansal", "अधिवक्ता स्वाति बंसल", "Digital bar-dues receipts with instant verification QR demo."),
            ("Adv. Pankaj Mittal", "अधिवक्ता पंकज मित्तल", "Double-entry ledger audit and zero-cash fee collection desk."),
            ("Adv. Deepika Chauhan", "अधिवक्ता दीपिका चौहान", "Dedicated emergency medical reserve and transparent tendering."),
        ],
    },
    {
        "seat_no": 7,
        "post_code": "SEAT-7",
        "post_title_en": "Seat 7 — Library & Welfare Secretary",
        "post_title_hi": "सीट 7 — पुस्तकालय एवं कल्याण सचिव",
        "candidates": [
            ("Adv. Alok Srivastav", "अधिवक्ता आलोक श्रीवास्तव", "Legal database terminals and extended evening reading hours."),
            ("Adv. Niharika Rai", "अधिवक्ता निहारिका राय", "Annual medical checkup camp and welfare grant tracking."),
            ("Adv. Tarun Malhotra", "अधिवक्ता तरुण मल्होत्रा", "Quiet research pods and updated statutory commentary shelves."),
            ("Adv. Sunidhi Yadav", "अधिवक्ता सुनिधि यादव", "Digital moot & drafting clinic plus first-aid station upgrades."),
        ],
    },
]


def _seed_hash_shares(seat_no: int) -> list[int]:
    """Deterministic realistic vote distribution summing to exactly 4,000 for simulation baseline."""
    weights = [
        [1420, 1080, 890, 610],
        [1290, 1170, 910, 630],
        [1350, 1020, 960, 670],
        [1480, 1190, 780, 550],
        [1210, 1140, 990, 660],
        [1390, 1060, 870, 680],
        [1310, 1120, 920, 650],
    ]
    return weights[(seat_no - 1) % len(weights)]


def build_tally_summary_from_counts(
    seat_definitions: list[dict],
    live_tally_counts: dict[str, dict[str, int]],
    voters_per_seat: int = DEFAULT_VOTERS_PER_SEAT,
) -> dict:
    """Build a structured aggregate tally summary across all configured seats."""
    seats_out = []
    grand_cast = 0
    grand_target = len(seat_definitions) * voters_per_seat
    for seat in seat_definitions:
        code = seat["post_code"]
        counts_map = live_tally_counts.get(code, {})
        cand_rows = []
        seat_cast = 0
        for cand in seat["candidates"]:
            c_id = cand["candidate_id"]
            val = int(counts_map.get(c_id, 0))
            seat_cast += val
            cand_rows.append(
                {
                    "candidate_id": c_id,
                    "name": cand["display_name_en"],
                    "name_hi": cand["display_name_hi"],
                    "ballot_serial_demo": cand["ballot_serial_demo"],
                    "simulated_count": val,
                }
            )
        grand_cast += seat_cast
        seats_out.append(
            {
                "seat_no": seat["seat_no"],
                "post_code": code,
                "post_title_en": seat["post_title_en"],
                "post_title_hi": seat["post_title_hi"],
                "voters_target": voters_per_seat,
                "simulated_cast": seat_cast,
                "turnout_percent": round((seat_cast / voters_per_seat) * 100, 2) if voters_per_seat else 0.0,
                "candidates": cand_rows,
            }
        )
    return {
        "eligible_roll_total_demo": grand_target,
        "simulated_turnout_count": grand_cast,
        "simulated_turnout_percent": round((grand_cast / grand_target) * 100, 2) if grand_target else 0.0,
        "seats_count": len(seat_definitions),
        "candidates_per_seat": 4,
        "voters_per_seat": voters_per_seat,
        "posts": seats_out,
    }


def ensure_seven_seat_simulation_seeded(
    db: Session,
    *,
    jurisdiction: Jurisdiction | None = None,
    ruleset: ElectionRuleset | None = None,
    scrutiny_user: User | None = None,
    admin_user: User | None = None,
) -> dict:
    """Idempotently seed the 7-seat x 4-candidate x 4,000-voter simulation demo scenario."""
    existing = db.execute(
        select(SimulationScenario).where(SimulationScenario.code == SIM_SCENARIO_CODE)
    ).scalar_one_or_none()
    if existing:
        return {"already_seeded": True, "scenario_id": str(existing.id), "election_id": str(existing.election_id)}

    if jurisdiction is None:
        jurisdiction = db.execute(select(Jurisdiction).where(Jurisdiction.code == "GBA")).scalar_one_or_none()
    if jurisdiction is None:
        return {"skipped": "gba_jurisdiction_not_seeded"}

    if ruleset is None:
        ruleset = db.execute(
            select(ElectionRuleset).where(ElectionRuleset.jurisdiction_id == jurisdiction.id, ElectionRuleset.is_active.is_(True))
        ).scalars().first()
    if scrutiny_user is None:
        scrutiny_user = db.execute(select(User).where(User.email == "scrutiny.gba@dbes.demo")).scalar_one_or_none()
    if admin_user is None:
        admin_user = db.execute(select(User).where(User.email == "admin.gba@dbes.demo")).scalar_one_or_none()
    if not ruleset or not scrutiny_user:
        return {"skipped": "dependencies_missing"}

    now = datetime.now(timezone.utc)
    election = db.execute(select(Election).where(Election.code == SIM_ELECTION_CODE)).scalar_one_or_none()
    if not election:
        election = Election(
            jurisdiction_id=jurisdiction.id,
            ruleset_id=ruleset.id,
            code=SIM_ELECTION_CODE,
            title_en="GBA 7-Seat Multi-Candidate Simulation (28,000 Voters Demo)",
            title_hi="जीबीए 7-सीट बहु-प्रत्याशी सिमुलेशन (28,000 मतदाता डेमो)",
            description_en=(
                "Fictional interactive & load demonstration scenario with 7 independent seats, "
                "4 approved candidates per seat (28 total), and 4,000 simulated voters per seat (28,000 total)."
            ),
            description_hi=(
                "7 स्वतंत्र सीटों, प्रत्येक सीट पर 4 स्वीकृत प्रत्याशियों (कुल 28) और प्रति सीट 4,000 काल्पनिक मतदाताओं "
                "(कुल 28,000) के साथ काल्पनिक इंटरैक्टिव एवं लोड प्रदर्शन परिदृश्य।"
            ),
            election_year=2026,
            status="published_roll",
            nomination_start_at=now - timedelta(days=15),
            nomination_end_at=now - timedelta(days=10),
            scrutiny_start_at=now - timedelta(days=9),
            scrutiny_end_at=now - timedelta(days=5),
            final_roll_publish_at=now - timedelta(days=2),
            schedule_events=[
                {"stage_en": "7-Seat Configuration", "stage_hi": "7-सीट विन्यास", "date": "2026-12-18"},
                {"stage_en": "28 Candidates Scrubbed", "stage_hi": "28 प्रत्याशी संवीक्षा", "date": "2026-12-19"},
                {"stage_en": "28K Simulation & Stress Demo", "stage_hi": "28K सिमुलेशन परीक्षण", "date": "2026-12-20"},
            ],
            posts_config=[
                {
                    "code": s["post_code"],
                    "seat_no": s["seat_no"],
                    "title_en": s["post_title_en"],
                    "title_hi": s["post_title_hi"],
                    "voters_target": DEFAULT_VOTERS_PER_SEAT,
                }
                for s in SEAT_SPECIFICATIONS
            ],
            is_demo=True,
            created_by=admin_user.id if admin_user else scrutiny_user.id,
        )
        db.add(election)
        db.flush()

    advocate_role = db.execute(select(Role).where(Role.code == "advocate")).scalar_one_or_none()
    sim_pw_hash = hash_password(f"SimCand#{uuid.uuid4().hex}")

    seat_definitions: list[dict] = []
    live_tally_counts: dict[str, dict[str, int]] = {}
    cand_seq = 1

    for seat_spec in SEAT_SPECIFICATIONS:
        seat_no = seat_spec["seat_no"]
        post_code = seat_spec["post_code"]
        seat_cands: list[dict] = []
        seat_counts: dict[str, int] = {}
        shares = _seed_hash_shares(seat_no)

        for serial, (name_en, name_hi, manifesto_en) in enumerate(seat_spec["candidates"], start=1):
            email = f"simcand.{cand_seq:02d}@simulation.invalid"
            enroll_no = f"UP/DEMO/SIM/{3000 + cand_seq}"

            user = db.execute(select(User).where(User.email == email)).scalar_one_or_none()
            if not user:
                user = User(
                    email=email,
                    full_name=f"{name_en} (Sim Demo)",
                    full_name_hi=f"{name_hi} (सिम डेमो)",
                    password_hash=sim_pw_hash,
                    mfa_enabled=False,
                    is_active=True,
                    is_verified=True,
                    is_demo_account=True,
                )
                db.add(user)
                db.flush()
                if advocate_role:
                    db.add(
                        UserRoleAssignment(
                            user_id=user.id,
                            role_id=advocate_role.id,
                            jurisdiction_id=jurisdiction.id,
                            granted_by=admin_user.id if admin_user else None,
                            reason="7-seat simulation fictional candidate seed",
                            is_active=True,
                        )
                    )

            adv = db.execute(select(Advocate).where(Advocate.user_id == user.id)).scalar_one_or_none()
            if not adv:
                adv = Advocate(
                    user_id=user.id,
                    primary_jurisdiction_id=jurisdiction.id,
                    bar_enrollment_number=enroll_no,
                    cop_number=f"COP/SIM/2026/{3000 + cand_seq}",
                    enrollment_year=2010 + (cand_seq % 11),
                    practice_city="Ghaziabad",
                    chamber_address_demo=f"Sim Chamber-{300 + cand_seq}, Court Campus",
                    bar_dues_cleared_demo=True,
                    cop_valid_demo=True,
                    bio_en=f"Fictional simulation standing candidate for {seat_spec['post_title_en']}.",
                    bio_hi=f"{seat_spec['post_title_hi']} हेतु काल्पनिक सिमुलेशन प्रत्याशी।",
                    verification_status="verified",
                    eligibility_status="verified",
                    status_note="Approved fictional simulation candidate.",
                    last_reviewed_by_id=scrutiny_user.id,
                    last_reviewed_at=now,
                    is_demo_record=True,
                )
                db.add(adv)
                db.flush()

            cand = db.execute(
                select(Candidate).where(
                    Candidate.election_id == election.id,
                    Candidate.advocate_id == adv.id,
                    Candidate.post_code == post_code,
                )
            ).scalar_one_or_none()
            if not cand:
                cand = Candidate(
                    election_id=election.id,
                    jurisdiction_id=jurisdiction.id,
                    advocate_id=adv.id,
                    post_code=post_code,
                    post_title_en=seat_spec["post_title_en"],
                    post_title_hi=seat_spec["post_title_hi"],
                    display_name_en=f"{name_en} (Sim Demo)",
                    display_name_hi=f"{name_hi} (सिम डेमो)",
                    ballot_serial_demo=serial,
                    manifesto_summary_en=manifesto_en,
                    manifesto_summary_hi=f"{seat_spec['post_title_hi']} हेतु काल्पनिक घोषणापत्र बिंदु।",
                    public_profile_approved=True,
                    status="approved",
                    is_demo=True,
                )
                db.add(cand)
                db.flush()

            c_id_str = str(cand.id)
            seat_cands.append(
                {
                    "candidate_id": c_id_str,
                    "display_name_en": cand.display_name_en,
                    "display_name_hi": cand.display_name_hi,
                    "ballot_serial_demo": serial,
                    "manifesto_summary_en": cand.manifesto_summary_en,
                    "manifesto_summary_hi": cand.manifesto_summary_hi,
                    "masked_enrollment_ref": mask_enrollment_ref(enroll_no),
                }
            )
            seat_counts[c_id_str] = shares[serial - 1]
            cand_seq += 1

        seat_definitions.append(
            {
                "seat_no": seat_no,
                "post_code": post_code,
                "post_title_en": seat_spec["post_title_en"],
                "post_title_hi": seat_spec["post_title_hi"],
                "voters_target": DEFAULT_VOTERS_PER_SEAT,
                "candidates": seat_cands,
            }
        )
        live_tally_counts[post_code] = seat_counts

    # Seed one roll sample row per seat placeholder only if none exists on this election (keep public roll light)
    existing_roll = db.execute(
        select(ElectoralRollEntry).where(ElectoralRollEntry.election_id == election.id)
    ).scalars().first()
    if not existing_roll and seat_definitions:
        first_adv = db.execute(select(Advocate).where(Advocate.bar_enrollment_number == "UP/DEMO/SIM/3001")).scalar_one()
        db.add(
            ElectoralRollEntry(
                election_id=election.id,
                jurisdiction_id=jurisdiction.id,
                advocate_id=first_adv.id,
                roll_serial_number="SIM7-SAMPLE-001",
                public_display_name="Adv. Arvind Pratap Singh (Sim Candidate Sample)",
                masked_enrollment_ref=mask_enrollment_ref(first_adv.bar_enrollment_number),
                eligibility_state="verified",
                roll_status="approved",
                verified_by_officer_id=scrutiny_user.id,
                verified_at=now,
                verification_reason="Representative demo candidate extract (full 28,000 simulated voters run in isolated dbes_sim_bench).",
                is_demo=True,
            )
        )

    tally_summary = build_tally_summary_from_counts(seat_definitions, live_tally_counts, DEFAULT_VOTERS_PER_SEAT)
    tally_run = TallyRun(
        jurisdiction_id=jurisdiction.id,
        election_id=election.id,
        run_label="GBA-SIM-7SEATS-28K-BASELINE",
        run_mode="fictional_simulation_only",
        aggregate_summary=tally_summary,
        discrepancy_count=0,
        reconciliation_notes=(
            "Baseline fictional simulation across 7 seats x 4 candidates x 4,000 voters/seat (28,000 total). "
            "Isolated stress test updates benchmark telemetry."
        ),
        prepared_by_officer_id=scrutiny_user.id,
    )
    db.add(tally_run)
    db.flush()

    scenario = SimulationScenario(
        code=SIM_SCENARIO_CODE,
        jurisdiction_id=jurisdiction.id,
        election_id=election.id,
        tally_run_id=tally_run.id,
        title_en="7-Seat Multi-Candidate Simulation (4 Candidates x 4,000 Voters/Seat = 28,000 Total)",
        title_hi="7-सीट बहु-प्रत्याशी सिमुलेशन (प्रति सीट 4 प्रत्याशी x 4,000 मतदाता = कुल 28,000)",
        seats_count=7,
        candidates_per_seat=4,
        voters_per_seat=DEFAULT_VOTERS_PER_SEAT,
        total_target_voters=28000,
        seat_definitions=seat_definitions,
        live_tally_counts=live_tally_counts,
        interactive_selections_count=0,
        benchmark_summary={
            "status": "baseline_ready",
            "total_voters_configured": 28000,
            "seats_count": 7,
            "voters_per_seat": 4000,
            "candidates_per_seat": 4,
            "note": "Run scripts/run_28k_simulation_benchmark.py to populate live PostgreSQL + ASGI stress telemetry.",
        },
        run_mode="fictional_simulation_only",
        is_demo=True,
    )
    db.add(scenario)
    db.flush()
    return {"already_seeded": False, "scenario_id": str(scenario.id), "election_id": str(election.id)}


def simulate_cohort_wave(
    counts: dict[str, dict[str, int]],
    seat_definitions: list[dict],
    *,
    seat_code: str,
    candidate_id: str | None,
    batch_count: int,
    voters_per_seat: int = DEFAULT_VOTERS_PER_SEAT,
    seed_int: int | None = None,
) -> tuple[dict[str, dict[str, int]], int]:
    """Advance simulated counts cleanly up to seat capacity (4,000) for a chosen candidate or randomized cohort."""
    new_counts = {k: dict(v) for k, v in counts.items()}
    seat_map = new_counts.setdefault(seat_code, {})
    seat_def = next((s for s in seat_definitions if s["post_code"] == seat_code), None)
    if not seat_def:
        return new_counts, 0

    current_total = sum(int(v) for v in seat_map.values())
    remaining_cap = max(0, voters_per_seat - current_total)
    applied = min(batch_count, remaining_cap)
    if applied <= 0:
        return new_counts, 0

    cand_ids = [c["candidate_id"] for c in seat_def["candidates"]]
    if candidate_id and candidate_id in cand_ids:
        seat_map[candidate_id] = int(seat_map.get(candidate_id, 0)) + applied
    else:
        rng = random.Random(seed_int or int.from_bytes(hashlib.sha256(f"{seat_code}:{current_total}".encode()).digest()[:4], "big"))
        weights = [0.35, 0.28, 0.22, 0.15]
        picks = rng.choices(cand_ids, weights=weights[: len(cand_ids)], k=applied)
        for p in picks:
            seat_map[p] = int(seat_map.get(p, 0)) + 1

    return new_counts, applied
