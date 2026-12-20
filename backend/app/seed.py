"""Idempotent fictional demonstration dataset seeder for GBA and BCUP jurisdictions.

Reads local demo passwords from environment variables (never hardcoded in source).
"""

from datetime import datetime, timedelta, timezone
import os
from pathlib import Path
import secrets

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.admin.models import BackupRecord, CorrectionRequest, SystemSetting
from app.advocates.models import Advocate, AdvocateDocument
from app.appeals.models import Appeal
from app.auth.models import User
from app.candidates.models import Candidate
from app.complaints.models import Complaint
from app.core.audit_chain import record_audit_event, record_security_event
from app.core.security import generate_totp_secret, hash_password, mask_enrollment_ref, sha256_hex
from app.database import db_session_scope
from app.elections.models import Election, ElectoralRollEntry, PublicNotice
from app.eligibility.models import EligibilityReview
from app.eligibility.service import compute_advisory_flags
from app.jurisdictions.models import ElectionRuleset, Jurisdiction
from app.nominations.models import Nomination
from app.notifications.models import Notification
from app.results.models import CertifiedResult, TallyRun
from app.scrutiny.models import Objection, ScrutinyReview
from app.simulations.service import ensure_seven_seat_simulation_seeded
from app.users.models import (
    ElectionOfficer,
    Permission,
    Role,
    RolePermission,
    UserRoleAssignment,
)

PERMISSIONS = [
    ("advocates:read_restricted", "View restricted advocate records within jurisdiction"),
    ("jurisdiction:read_rulesets", "View jurisdiction rulesets"),
    ("elections:configure", "Create/update elections, schedules, rulesets, notices"),
    ("scrutiny:review", "Review advocates, nominations, objections, and roll entries"),
    ("scrutiny:assign", "Assign scrutiny tasks and deadlines to officers"),
    ("scrutiny:decide_eligibility", "Record final human eligibility and appeal decisions"),
    ("scrutiny:export", "Export scrutiny verification CSV/PDF reports"),
    ("complaints:oversight", "Triage and investigate confidential complaints"),
    ("users:read", "View user directory and officer roster"),
    ("users:manage_roles", "Assign and revoke jurisdiction-scoped roles"),
    ("users:manage_officers", "Appoint and configure election officers"),
    ("audit:read", "Inspect append-only audit logs, security events, health, backups"),
    ("audit:export", "Export audit CSV/PDF reports"),
    ("admin:corrections", "Submit non-destructive correction requests"),
    ("admin:approve_correction", "Approve/reject correction requests (separation of duties)"),
    ("admin:security_manage", "Resolve security events, record backups, update settings"),
    ("results:read", "View fictional tally runs and result certification workflows"),
    ("results:prepare", "Create fictional demonstration tally runs and draft results"),
    ("results:verify", "Independently verify reconciliation before certification"),
    ("results:certify", "Certify and publish fictional demonstration results"),
]

ROLE_MATRIX = {
    "advocate": ("Advocate (Demo)", "अधिवक्ता (डेमो)", False, ["jurisdiction:read_rulesets"]),
    "scrutiny_officer": (
        "Scrutiny Officer",
        "संवीक्षा अधिकारी",
        True,
        [
            "advocates:read_restricted",
            "jurisdiction:read_rulesets",
            "scrutiny:review",
            "scrutiny:decide_eligibility",
            "scrutiny:export",
        ],
    ),
    "chief_scrutiny_officer": (
        "Chief Scrutiny Officer",
        "मुख्य संवीक्षा अधिकारी",
        True,
        [
            "advocates:read_restricted",
            "jurisdiction:read_rulesets",
            "scrutiny:review",
            "scrutiny:assign",
            "scrutiny:decide_eligibility",
            "scrutiny:export",
            "complaints:oversight",
            "users:read",
            "results:read",
            "results:verify",
        ],
    ),
    "election_admin": (
        "Election Administrator",
        "निर्वाचन प्रशासक",
        True,
        [
            "advocates:read_restricted",
            "jurisdiction:read_rulesets",
            "elections:configure",
            "scrutiny:review",
            "scrutiny:assign",
            "scrutiny:export",
            "complaints:oversight",
            "users:read",
            "users:manage_roles",
            "users:manage_officers",
            "audit:read",
            "audit:export",
            "admin:corrections",
            "admin:approve_correction",
            "admin:security_manage",
            "results:read",
            "results:prepare",
            "results:verify",
            "results:certify",
        ],
    ),
    "auditor": (
        "Election Auditor",
        "निर्वाचन लेखा परीक्षक",
        True,
        [
            "jurisdiction:read_rulesets",
            "audit:read",
            "audit:export",
            "users:read",
            "results:read",
        ],
    ),
    "super_admin": (
        "System Super Administrator",
        "प्रणाली महाप्रशासक",
        True,
        [p[0] for p in PERMISSIONS],
    ),
}


def _get_or_create_permissions(db: Session) -> dict[str, Permission]:
    perm_map: dict[str, Permission] = {}
    for code, desc in PERMISSIONS:
        perm = db.execute(select(Permission).where(Permission.code == code)).scalar_one_or_none()
        if not perm:
            perm = Permission(code=code, description=desc)
            db.add(perm)
            db.flush()
        perm_map[code] = perm
    return perm_map


def _get_or_create_roles(db: Session, perm_map: dict[str, Permission]) -> dict[str, Role]:
    role_map: dict[str, Role] = {}
    for code, (name, name_hi, mfa_req, perm_codes) in ROLE_MATRIX.items():
        role = db.execute(select(Role).where(Role.code == code)).scalar_one_or_none()
        if not role:
            role = Role(
                code=code,
                name=name,
                name_hi=name_hi,
                description=f"{name} role within DBES jurisdiction RBAC.",
                is_restricted_mfa_required=mfa_req,
            )
            db.add(role)
            db.flush()
        for pcode in perm_codes:
            p = perm_map[pcode]
            exists = db.execute(
                select(RolePermission).where(
                    RolePermission.role_id == role.id, RolePermission.permission_id == p.id
                )
            ).scalar_one_or_none()
            if not exists:
                db.add(RolePermission(role_id=role.id, permission_id=p.id))
        role_map[code] = role
    db.flush()
    return role_map


def _upsert_user(
    db: Session,
    *,
    email: str,
    full_name: str,
    full_name_hi: str,
    plain_password: str,
    mfa_enabled: bool,
    preferred_language: str = "en",
) -> tuple[User, str | None]:
    user = db.execute(select(User).where(User.email == email)).scalar_one_or_none()
    if user:
        return user, user.mfa_secret_encrypted
    totp_secret = generate_totp_secret() if mfa_enabled else None
    user = User(
        email=email,
        password_hash=hash_password(plain_password),
        full_name=full_name,
        full_name_hi=full_name_hi,
        preferred_language=preferred_language,
        mfa_enabled=mfa_enabled,
        mfa_secret_encrypted=totp_secret,
        is_active=True,
        is_verified=True,
        is_demo_account=True,
    )
    db.add(user)
    db.flush()
    return user, totp_secret


def _ensure_role_assignment(
    db: Session, *, user: User, role: Role, jurisdiction_id, granted_by: User | None = None
) -> None:
    existing = db.execute(
        select(UserRoleAssignment).where(
            UserRoleAssignment.user_id == user.id,
            UserRoleAssignment.role_id == role.id,
            UserRoleAssignment.jurisdiction_id == jurisdiction_id,
        )
    ).scalar_one_or_none()
    if not existing:
        db.add(
            UserRoleAssignment(
                user_id=user.id,
                role_id=role.id,
                jurisdiction_id=jurisdiction_id,
                granted_by=granted_by.id if granted_by else None,
                reason="Initial fictional demonstration seed",
                is_active=True,
            )
        )


def seed_all(db: Session, write_credentials_sheet: bool = True) -> dict:
    """Seed jurisdictions, RBAC, fictional elections, advocates, scrutiny & audit records."""
    voter_pw = os.environ.get("DBES_DEMO_VOTER_PASSWORD") or f"VoterDemo#{secrets.token_hex(4)}"
    officer_pw = os.environ.get("DBES_DEMO_OFFICER_PASSWORD") or f"ScrutinyDemo#{secrets.token_hex(4)}"
    admin_pw = os.environ.get("DBES_DEMO_ADMIN_PASSWORD") or f"AdminDemo#{secrets.token_hex(4)}"

    perm_map = _get_or_create_permissions(db)
    role_map = _get_or_create_roles(db, perm_map)

    # 1. Jurisdictions
    gba = db.execute(select(Jurisdiction).where(Jurisdiction.code == "GBA")).scalar_one_or_none()
    if not gba:
        gba = Jurisdiction(
            code="GBA",
            name_en="Ghaziabad Bar Association",
            name_hi="गाज़ियाबाद बार एसोसिएशन",
            jurisdiction_type="bar_association",
            state="Uttar Pradesh",
            district="Ghaziabad",
            statutory_reference_note=(
                "Demo configuration modeled for District Bar Association rules; subject to formal bye-law review."
            ),
            description_en="District Bar Association jurisdiction for Ghaziabad District Courts (Fictional Demo).",
            description_hi="गाज़ियाबाद जिला न्यायालयों हेतु बार एसोसिएशन क्षेत्राधिकार (काल्पनिक डेमो)।",
        )
        db.add(gba)

    bcup = db.execute(select(Jurisdiction).where(Jurisdiction.code == "BCUP")).scalar_one_or_none()
    if not bcup:
        bcup = Jurisdiction(
            code="BCUP",
            name_en="Bar Council of Uttar Pradesh",
            name_hi="उत्तर प्रदेश बार काउंसिल",
            jurisdiction_type="state_bar_council",
            state="Uttar Pradesh",
            district=None,
            statutory_reference_note=(
                "Demo configuration modeled for State Bar Council rules; subject to formal statutory review."
            ),
            description_en="State Bar Council jurisdiction across Uttar Pradesh (Fictional Demo).",
            description_hi="उत्तर प्रदेश राज्य बार काउंसिल क्षेत्राधिकार (काल्पनिक डेमो)।",
        )
        db.add(bcup)
    db.flush()

    # Check if already seeded
    existing_election = db.execute(select(Election).where(Election.code == "GBA-DEMO-2026")).scalar_one_or_none()
    if existing_election:
        sim_res = ensure_seven_seat_simulation_seeded(db, jurisdiction=gba)
        if not sim_res.get("already_seeded"):
            db.commit()
        return {"already_seeded": True, "gba_id": str(gba.id), "bcup_id": str(bcup.id), "simulation": sim_res}

    # 2. Rulesets (distinct GBA vs BCUP rules)
    gba_rules = ElectionRuleset(
        jurisdiction_id=gba.id,
        version=1,
        title_en="GBA Model Election Ruleset v1 (Demo)",
        title_hi="जीबीए आदर्श निर्वाचन नियमावली v1 (डेमो)",
        min_practice_years_voter=1,
        min_practice_years_candidate=5,
        requires_cop=True,
        requires_bar_dues_clearance=True,
        public_roll_publication_allowed=True,
        nomination_proposer_count=2,
        nomination_seconder_count=2,
        security_deposit_demo_inr=2500,
        objection_window_hours=48,
        appeal_window_hours=48,
        require_dual_certification=True,
        rule_notes_en="GBA requires local chamber verification, CoP check, and local bar dues clearance.",
        rule_notes_hi="जीबीए में स्थानीय चैंबर सत्यापन, सीओपी जांच और बार शुल्क समाशोधन आवश्यक है।",
    )
    bcup_rules = ElectionRuleset(
        jurisdiction_id=bcup.id,
        version=1,
        title_en="BCUP State Council Election Ruleset v1 (Demo)",
        title_hi="यूपी बार काउंसिल निर्वाचन नियमावली v1 (डेमो)",
        min_practice_years_voter=0,
        min_practice_years_candidate=10,
        requires_cop=True,
        requires_bar_dues_clearance=False,
        public_roll_publication_allowed=False,
        nomination_proposer_count=5,
        nomination_seconder_count=5,
        security_deposit_demo_inr=10000,
        objection_window_hours=72,
        appeal_window_hours=72,
        require_dual_certification=True,
        rule_notes_en="BCUP restricts individual roll disclosure publicly and requires 10 years practice for council candidates.",
        rule_notes_hi="बीसीयूपी में व्यक्तिगत मतदाता सूची सार्वजनिक नहीं की जाती और प्रत्याशी हेतु 10 वर्ष अनुभव आवश्यक है।",
    )
    db.add_all([gba_rules, bcup_rules])
    db.flush()

    # 3. Officers & Admins (MFA enabled, strictly isolated by jurisdiction)
    super_admin, sa_totp = _upsert_user(
        db, email="superadmin@dbes.demo", full_name="Demo System Super Admin", full_name_hi="डेमो महाप्रशासक",
        plain_password=admin_pw, mfa_enabled=True,
    )
    _ensure_role_assignment(db, user=super_admin, role=role_map["super_admin"], jurisdiction_id=None)

    gba_admin, gba_admin_totp = _upsert_user(
        db, email="admin.gba@dbes.demo", full_name="Rajeshwar Prasad (GBA Admin)", full_name_hi="राजेश्वर प्रसाद (जीबीए प्रशासक)",
        plain_password=admin_pw, mfa_enabled=True,
    )
    _ensure_role_assignment(db, user=gba_admin, role=role_map["election_admin"], jurisdiction_id=gba.id, granted_by=super_admin)

    gba_chief, gba_chief_totp = _upsert_user(
        db, email="chief.gba@dbes.demo", full_name="Meenakshi Verma (GBA Chief Scrutiny)", full_name_hi="मीनाक्षी वर्मा (मुख्य संवीक्षा)",
        plain_password=officer_pw, mfa_enabled=True,
    )
    _ensure_role_assignment(db, user=gba_chief, role=role_map["chief_scrutiny_officer"], jurisdiction_id=gba.id, granted_by=gba_admin)

    gba_scrutiny, gba_scr_totp = _upsert_user(
        db, email="scrutiny.gba@dbes.demo", full_name="Anil Kumar Sharma (GBA Scrutiny)", full_name_hi="अनिल कुमार शर्मा (संवीक्षा अधिकारी)",
        plain_password=officer_pw, mfa_enabled=True,
    )
    _ensure_role_assignment(db, user=gba_scrutiny, role=role_map["scrutiny_officer"], jurisdiction_id=gba.id, granted_by=gba_admin)

    bcup_admin, bcup_admin_totp = _upsert_user(
        db, email="admin.bcup@dbes.demo", full_name="Dr. Shalini Tiwari (BCUP Admin)", full_name_hi="डॉ. शालिनी तिवारी (बीसीयूपी प्रशासक)",
        plain_password=admin_pw, mfa_enabled=True,
    )
    _ensure_role_assignment(db, user=bcup_admin, role=role_map["election_admin"], jurisdiction_id=bcup.id, granted_by=super_admin)

    bcup_scrutiny, bcup_scr_totp = _upsert_user(
        db, email="scrutiny.bcup@dbes.demo", full_name="Vivekanand Mishra (BCUP Scrutiny)", full_name_hi="विवेकानंद मिश्र (संवीक्षा अधिकारी)",
        plain_password=officer_pw, mfa_enabled=True,
    )
    _ensure_role_assignment(db, user=bcup_scrutiny, role=role_map["scrutiny_officer"], jurisdiction_id=bcup.id, granted_by=bcup_admin)

    gba_auditor, gba_aud_totp = _upsert_user(
        db, email="auditor.gba@dbes.demo", full_name="S. K. Saxena (GBA Auditor)", full_name_hi="एस. के. सक्सेना (लेखा परीक्षक)",
        plain_password=admin_pw, mfa_enabled=True,
    )
    _ensure_role_assignment(db, user=gba_auditor, role=role_map["auditor"], jurisdiction_id=gba.id, granted_by=super_admin)

    db.add_all([
        ElectionOfficer(
            user_id=gba_scrutiny.id, jurisdiction_id=gba.id, officer_code="GBA-OFF-001",
            designation_en="Scrutiny Officer (Roll & Nominations)", designation_hi="संवीक्षा अधिकारी",
            appointed_by=gba_admin.id,
        ),
        ElectionOfficer(
            user_id=gba_chief.id, jurisdiction_id=gba.id, officer_code="GBA-OFF-002",
            designation_en="Chief Scrutiny & Appellate Officer", designation_hi="मुख्य संवीक्षा एवं अपीलीय अधिकारी",
            appointed_by=gba_admin.id,
        ),
        ElectionOfficer(
            user_id=bcup_scrutiny.id, jurisdiction_id=bcup.id, officer_code="BCUP-OFF-001",
            designation_en="State Scrutiny Officer (BCUP)", designation_hi="राज्य संवीक्षा अधिकारी",
            appointed_by=bcup_admin.id,
        ),
    ])

    # 4. Elections
    now = datetime.now(timezone.utc)
    gba_elec = Election(
        jurisdiction_id=gba.id,
        ruleset_id=gba_rules.id,
        code="GBA-DEMO-2026",
        title_en="Ghaziabad Bar Association Annual Executive Election 2026 (Demo)",
        title_hi="गाज़ियाबाद बार एसोसिएशन वार्षिक कार्यकारिणी निर्वाचन 2026 (डेमो)",
        description_en="Fictional administrative demonstration covering voter verification, nominations, objections, and certification.",
        description_hi="मतदाता सत्यापन, नामांकन, आपत्तियों और प्रमाणन का काल्पनिक प्रशासनिक प्रदर्शन।",
        election_year=2026,
        status="scrutiny",
        nomination_start_at=now - timedelta(days=10),
        nomination_end_at=now + timedelta(days=2),
        scrutiny_start_at=now,
        scrutiny_end_at=now + timedelta(days=5),
        objection_deadline_at=now + timedelta(days=7),
        final_roll_publish_at=now + timedelta(days=10),
        schedule_events=[
            {"stage_en": "Provisional Roll Publication", "stage_hi": "अनंतिम मतदाता सूची प्रकाशन", "date": "2026-12-10"},
            {"stage_en": "Nomination Filing Window", "stage_hi": "नामांकन दाखिल अवधि", "date": "2026-12-15 to 2026-12-20"},
            {"stage_en": "Human Scrutiny & Objections", "stage_hi": "मानवीय संवीक्षा एवं आपत्तियाँ", "date": "2026-12-21 to 2026-12-25"},
            {"stage_en": "Certified Roll & Workflow Closure (Demo)", "stage_hi": "प्रमाणित सूची प्रकाशन (डेमो)", "date": "2026-12-28"},
        ],
        posts_config=[
            {"code": "PRESIDENT", "title_en": "President", "title_hi": "अध्यक्ष", "seats": 1},
            {"code": "SECRETARY", "title_en": "General Secretary", "title_hi": "महासचिव", "seats": 1},
            {"code": "TREASURER", "title_en": "Treasurer", "title_hi": "कोषाध्यक्ष", "seats": 1},
        ],
        created_by=gba_admin.id,
    )
    gba_past = Election(
        jurisdiction_id=gba.id,
        ruleset_id=gba_rules.id,
        code="GBA-DEMO-2025",
        title_en="Ghaziabad Bar Association Election 2025 (Historical Archive Demo)",
        title_hi="गाज़ियाबाद बार एसोसिएशन निर्वाचन 2025 (ऐतिहासिक अभिलेख डेमो)",
        description_en="Historical demonstration election showing completed certification workflow and aggregate turnout.",
        description_hi="पूर्ण प्रमाणन कार्यप्रवाह और समग्र मतदान प्रतिशत दर्शाने वाला ऐतिहासिक डेमो निर्वाचन।",
        election_year=2025,
        status="certified_demo",
        schedule_events=[{"stage_en": "Completed Demo Cycle", "stage_hi": "पूर्ण डेमो चक्र", "date": "2025-12-20"}],
        posts_config=[{"code": "PRESIDENT", "title_en": "President", "title_hi": "अध्यक्ष", "seats": 1}],
        created_by=gba_admin.id,
    )
    bcup_elec = Election(
        jurisdiction_id=bcup.id,
        ruleset_id=bcup_rules.id,
        code="BCUP-DEMO-2026",
        title_en="Bar Council of Uttar Pradesh General Election 2026 (Demo)",
        title_hi="उत्तर प्रदेश बार काउंसिल सामान्य निर्वाचन 2026 (डेमो)",
        description_en="State-level demonstration election with restricted voter roll publicity and higher candidate tenure.",
        description_hi="प्रतिबंधित मतदाता सूची प्रकाशन और राज्य स्तरीय नियमों के साथ काल्पनिक प्रदर्शन निर्वाचन।",
        election_year=2026,
        status="nomination_open",
        schedule_events=[
            {"stage_en": "State Roll Scrutiny", "stage_hi": "राज्य स्तरीय सूची संवीक्षा", "date": "2026-12-18"},
            {"stage_en": "Council Member Nominations", "stage_hi": "परिषद सदस्य नामांकन", "date": "2026-12-22"},
        ],
        posts_config=[{"code": "MEMBER", "title_en": "Council Member", "title_hi": "परिषद सदस्य", "seats": 25}],
        created_by=bcup_admin.id,
    )
    db.add_all([gba_elec, gba_past, bcup_elec])
    db.flush()

    # 5. Fictional Advocates across all 6 status states + both jurisdictions
    demo_advocates_spec = [
        ("advocate.arjun@dbes.demo", "Adv. Arjun Dev Chaudhary (Demo)", "अधिवक्ता अर्जुन देव चौधरी", gba, "UP/DEMO/GBA/1001", "COP/DEMO/2014/101", 2014, "Ghaziabad", True, True, "verified", "verified", "Verified after human document and CoP check."),
        ("advocate.priya@dbes.demo", "Adv. Priya Nandini Singh (Demo)", "अधिवक्ता प्रिया नंदिनी सिंह", gba, "UP/DEMO/GBA/1002", "COP/DEMO/2016/204", 2016, "Ghaziabad", True, True, "verified", "verified", "Verified for GBA electoral roll and candidate eligibility."),
        ("advocate.rohit@dbes.demo", "Adv. Rohit Malhotra (Demo)", "अधिवक्ता रोहित मल्होत्रा", gba, "UP/DEMO/GBA/1003", "COP/DEMO/2021/332", 2021, "Ghaziabad", False, True, "under_review", "under_review", "Local bar dues receipt pending scrutiny verification."),
        ("advocate.kavita@dbes.demo", "Adv. Kavita Agarwal (Demo)", "अधिवक्ता कविता अग्रवाल", gba, "UP/DEMO/GBA/1004", None, 2023, "Ghaziabad", False, False, "additional_info_required", "additional_info_required", "Please upload CoP demo document."),
        ("advocate.suresh@dbes.demo", "Adv. Suresh Chandra Tyagi (Demo)", "अधिवक्ता सुरेश चंद्र त्यागी", gba, "UP/DEMO/GBA/1005", "COP/DEMO/2018/511", 2018, "Ghaziabad", True, True, "appeal_pending", "appeal_pending", "Appeal submitted regarding initial roll exclusion."),
        ("advocate.nisha@dbes.demo", "Adv. Nisha Srivastava (Demo)", "अधिवक्ता निशा श्रीवास्तव", bcup, "UP/DEMO/BCUP/2001", "COP/DEMO/2011/801", 2011, "Lucknow", True, True, "verified", "verified", "Verified under BCUP State ruleset."),
        ("advocate.manoj@dbes.demo", "Adv. Manoj Kumar Dubey (Demo)", "अधिवक्ता मनोज कुमार दुबे", bcup, "UP/DEMO/BCUP/2002", "COP/DEMO/2019/802", 2019, "Prayagraj", True, True, "submitted", "submitted", "Initial BCUP demo profile submitted."),
    ]

    adv_by_email: dict[str, Advocate] = {}
    user_by_email: dict[str, User] = {}
    storage_base = Path(os.environ.get("DBES_DEMO_STORAGE_DIR", r"D:\DBES\backend\demo_storage"))

    for idx, (email, name_en, name_hi, jur, enroll, cop, yr, city, dues, cop_ok, ver_st, elig_st, note) in enumerate(demo_advocates_spec, start=1):
        usr, _ = _upsert_user(
            db, email=email, full_name=name_en, full_name_hi=name_hi, plain_password=voter_pw, mfa_enabled=False
        )
        _ensure_role_assignment(db, user=usr, role=role_map["advocate"], jurisdiction_id=jur.id)
        adv = Advocate(
            user_id=usr.id,
            primary_jurisdiction_id=jur.id,
            bar_enrollment_number=enroll,
            cop_number=cop,
            enrollment_year=yr,
            practice_city=city,
            chamber_address_demo=f"Chamber Demo-{100 + idx}, Court Campus ({city})",
            bar_dues_cleared_demo=dues,
            cop_valid_demo=cop_ok,
            bio_en=f"Fictional demonstration advocate practicing in {city} since {yr}.",
            bio_hi=f"{city} में {yr} से प्रैक्टिस करने वाले काल्पनिक डेमो अधिवक्ता।",
            verification_status=ver_st,
            eligibility_status=elig_st,
            status_note=note,
            last_reviewed_by_id=gba_scrutiny.id if jur.id == gba.id and ver_st != "submitted" else None,
            last_reviewed_at=now if ver_st != "submitted" else None,
            is_demo_record=True,
        )
        db.add(adv)
        db.flush()
        adv_by_email[email] = adv
        user_by_email[email] = usr

        # Sample fictional document
        j_dir = storage_base / str(jur.id)
        j_dir.mkdir(parents=True, exist_ok=True)
        sample_txt = f"FICTIONAL DEMO DOCUMENT ONLY\nAdvocate: {name_en}\nEnrollment: {enroll}\n".encode("utf-8")
        key = f"seed_{adv.id}_enroll.txt"
        (j_dir / key).write_bytes(sample_txt)
        db.add(
            AdvocateDocument(
                advocate_id=adv.id,
                jurisdiction_id=jur.id,
                document_type="enrollment_certificate",
                original_filename=f"demo_enrollment_{enroll.replace('/', '_')}.txt",
                storage_key=key,
                sha256_checksum=sha256_hex(sample_txt),
                mime_type="text/plain",
                file_size_bytes=len(sample_txt),
                is_fictional_demo=True,
                review_status="accepted" if ver_st == "verified" else "pending",
                reviewed_by=gba_scrutiny.id if jur.id == gba.id and ver_st == "verified" else None,
                reviewed_at=now if ver_st == "verified" else None,
            )
        )

        # Roll entry for verified advocates
        if elig_st == "verified":
            target_elec = gba_elec if jur.id == gba.id else bcup_elec
            db.add(
                ElectoralRollEntry(
                    election_id=target_elec.id,
                    jurisdiction_id=jur.id,
                    advocate_id=adv.id,
                    roll_serial_number=f"{target_elec.code}-00{idx}",
                    public_display_name=name_en,
                    masked_enrollment_ref=mask_enrollment_ref(enroll),
                    eligibility_state="verified",
                    roll_status="approved",
                    verified_by_officer_id=gba_scrutiny.id if jur.id == gba.id else bcup_scrutiny.id,
                    verified_at=now,
                    verification_reason="Human scrutiny verified demo documents and enrollment.",
                    is_demo=True,
                )
            )

        # Eligibility review + advisory flags
        target_elec = gba_elec if jur.id == gba.id else bcup_elec
        ruleset = gba_rules if jur.id == gba.id else bcup_rules
        flags = compute_advisory_flags(db, advocate=adv, ruleset=ruleset)
        db.add(
            EligibilityReview(
                advocate_id=adv.id,
                election_id=target_elec.id,
                jurisdiction_id=jur.id,
                assigned_officer_id=gba_scrutiny.id if jur.id == gba.id else bcup_scrutiny.id,
                automated_flags=flags,
                checklist_state={"enrollment_checked": True, "cop_checked": cop_ok},
                previous_status="submitted",
                final_decision=elig_st if elig_st in ("verified", "rejected") else None,
                decision_reason=note if elig_st in ("verified", "rejected") else None,
                decided_by_officer_id=(gba_scrutiny.id if jur.id == gba.id else bcup_scrutiny.id) if elig_st in ("verified", "rejected") else None,
                decided_at=now if elig_st in ("verified", "rejected") else None,
                review_deadline_at=now + timedelta(days=3),
                is_human_verified=elig_st in ("verified", "rejected"),
            )
        )

    db.flush()

    # 6. Candidates & Nominations (approved demo candidates for Public Portal)
    cand1 = Candidate(
        election_id=gba_elec.id,
        jurisdiction_id=gba.id,
        advocate_id=adv_by_email["advocate.arjun@dbes.demo"].id,
        post_code="PRESIDENT",
        post_title_en="President",
        post_title_hi="अध्यक्ष",
        display_name_en="Adv. Arjun Dev Chaudhary (Demo)",
        display_name_hi="अधिवक्ता अर्जुन देव चौधरी (डेमो)",
        ballot_serial_demo=1,
        manifesto_summary_en="Focus on digital library modernization, transparent welfare fund reporting, and young advocate mentorship.",
        manifesto_summary_hi="डिजिटल पुस्तकालय आधुनिकीकरण, पारदर्शी कल्याण कोष और युवा अधिवक्ता मार्गदर्शन पर केंद्रित।",
        public_profile_approved=True,
        status="approved",
        is_demo=True,
    )
    cand2 = Candidate(
        election_id=gba_elec.id,
        jurisdiction_id=gba.id,
        advocate_id=adv_by_email["advocate.priya@dbes.demo"].id,
        post_code="SECRETARY",
        post_title_en="General Secretary",
        post_title_hi="महासचिव",
        display_name_en="Adv. Priya Nandini Singh (Demo)",
        display_name_hi="अधिवक्ता प्रिया नंदिनी सिंह (डेमो)",
        ballot_serial_demo=2,
        manifesto_summary_en="Advocating faster chamber allotment transparency, bar dispensary upgrades, and paperless cause-list kiosks.",
        manifesto_summary_hi="चैंबर आवंटन पारदर्शिता, बार औषधालय सुधार और पेपरलेस कॉज़-लिस्ट कियोस्क हेतु संकल्पित।",
        public_profile_approved=True,
        status="approved",
        is_demo=True,
    )
    cand3 = Candidate(
        election_id=bcup_elec.id,
        jurisdiction_id=bcup.id,
        advocate_id=adv_by_email["advocate.nisha@dbes.demo"].id,
        post_code="MEMBER",
        post_title_en="Council Member",
        post_title_hi="परिषद सदस्य",
        display_name_en="Adv. Nisha Srivastava (Demo)",
        display_name_hi="अधिवक्ता निशा श्रीवास्तव (डेमो)",
        ballot_serial_demo=1,
        manifesto_summary_en="Strengthening continuing legal education and district bar medical insurance transparency across UP.",
        manifesto_summary_hi="उत्तर प्रदेश के सभी जिला बार संघों में सतत विधिक शिक्षा और स्वास्थ्य बीमा पारदर्शिता को सुदृढ़ करना।",
        public_profile_approved=True,
        status="approved",
        is_demo=True,
    )
    db.add_all([cand1, cand2, cand3])
    db.flush()

    db.add_all([
        Nomination(
            election_id=gba_elec.id, jurisdiction_id=gba.id,
            advocate_id=adv_by_email["advocate.arjun@dbes.demo"].id, candidate_id=cand1.id,
            post_code="PRESIDENT", post_title_en="President", post_title_hi="अध्यक्ष",
            proposer_advocate_ref="UP/DEMO/GBA/1002", seconder_advocate_ref="UP/DEMO/GBA/1005",
            scrutiny_status="accepted", scrutiny_officer_id=gba_scrutiny.id,
            scrutiny_reason="Verified proposer/seconder and 12 years practice tenure.", scrutinized_at=now,
        ),
        Nomination(
            election_id=gba_elec.id, jurisdiction_id=gba.id,
            advocate_id=adv_by_email["advocate.priya@dbes.demo"].id, candidate_id=cand2.id,
            post_code="SECRETARY", post_title_en="General Secretary", post_title_hi="महासचिव",
            proposer_advocate_ref="UP/DEMO/GBA/1001", seconder_advocate_ref="UP/DEMO/GBA/1005",
            scrutiny_status="accepted", scrutiny_officer_id=gba_scrutiny.id,
            scrutiny_reason="Verified proposer/seconder and cleared local bar dues.", scrutinized_at=now,
        ),
        Nomination(
            election_id=bcup_elec.id, jurisdiction_id=bcup.id,
            advocate_id=adv_by_email["advocate.nisha@dbes.demo"].id, candidate_id=cand3.id,
            post_code="MEMBER", post_title_en="Council Member", post_title_hi="परिषद सदस्य",
            proposer_advocate_ref="UP/DEMO/BCUP/2002", seconder_advocate_ref="UP/DEMO/BCUP/2002",
            scrutiny_status="accepted", scrutiny_officer_id=bcup_scrutiny.id,
            scrutiny_reason="Verified 15 years State Bar practice under BCUP demo rules.", scrutinized_at=now,
        ),
    ])

    # 7. Objections, Appeals, Complaints, Public Notices, Historical Demo Tally & Certified Result
    db.add(
        Objection(
            jurisdiction_id=gba.id,
            election_id=gba_elec.id,
            filed_by_user_id=user_by_email["advocate.rohit@dbes.demo"].id,
            subject_type="electoral_roll",
            subject_id=adv_by_email["advocate.rohit@dbes.demo"].id,
            title="Request to confirm recent bar dues receipt for roll inclusion (Demo)",
            grounds="Demo chamber dues receipt submitted physically; requesting verification before roll finalization.",
            evidence_reference="DEMO-RECEIPT-GBA-881",
            status="assigned",
            assigned_officer_id=gba_scrutiny.id,
        )
    )

    db.add(
        Appeal(
            jurisdiction_id=gba.id,
            election_id=gba_elec.id,
            appellant_user_id=user_by_email["advocate.suresh@dbes.demo"].id,
            advocate_id=adv_by_email["advocate.suresh@dbes.demo"].id,
            source_decision_type="verification",
            source_decision_id=adv_by_email["advocate.suresh@dbes.demo"].id,
            previous_decision_snapshot={
                "advocate_verification_status": "additional_info_required",
                "status_note": "Initial clerk note flagged chamber address discrepancy.",
            },
            grounds="Uploaded updated demo chamber lease document showing active practice in Ghaziabad.",
            evidence_reference="DEMO-APPEAL-GBA-09",
            status="appeal_pending",
        )
    )

    db.add_all([
        Complaint(
            tracking_code="CMP-GBA-104201",
            jurisdiction_id=gba.id,
            election_id=gba_elec.id,
            complainant_user_id=user_by_email["advocate.arjun@dbes.demo"].id,
            category="accessibility_issue",
            is_confidential=True,
            title="Request bilingual notice board PDF with larger font (Demo)",
            description="Fictional accessibility complaint requesting high-contrast notice formatting for senior advocates.",
            status="investigating",
            assigned_officer_id=gba_chief.id,
            internal_notes_restricted="Assigned to portal coordinator to ensure 14pt PDF template.",
        ),
        Complaint(
            tracking_code="CMP-BCUP-208812",
            jurisdiction_id=bcup.id,
            election_id=bcup_elec.id,
            complainant_user_id=user_by_email["advocate.nisha@dbes.demo"].id,
            category="roll_error",
            is_confidential=True,
            title="District suffix spelling correction in BCUP draft roll (Demo)",
            description="Fictional confidential complaint requesting non-destructive correction check on spelling.",
            status="submitted",
        ),
    ])

    db.add_all([
        PublicNotice(
            jurisdiction_id=gba.id,
            election_id=gba_elec.id,
            notice_number="GBA/ELC/2026/001-DEMO",
            notice_type="schedule",
            title_en="GBA 2026 Election Administration & Scrutiny Schedule (Demo)",
            title_hi="गाज़ियाबाद बार एसोसिएशन 2026 निर्वाचन संवीक्षा कार्यक्रम (डेमो)",
            body_en="Official demonstration notification detailing dates for roll verification, nominations, objections, and appeals.",
            body_hi="मतदाता सूची सत्यापन, नामांकन, आपत्तियों और अपीलों की तिथियों का प्रदर्शन अधिसूचना।",
            attachment_demo_name="GBA_2026_Schedule_Demo.pdf",
            is_published=True,
            published_by=gba_admin.id,
        ),
        PublicNotice(
            jurisdiction_id=bcup.id,
            election_id=bcup_elec.id,
            notice_number="BCUP/ELC/2026/014-DEMO",
            notice_type="announcement",
            title_en="BCUP Ruleset & Privacy Policy Notice for State Council Demo",
            title_hi="यूपी बार काउंसिल नियमावली एवं गोपनीयता सूचना (डेमो)",
            body_en="Notice clarifying that individual advocate rolls are protected under BCUP ruleset; aggregate counts are published.",
            body_hi="नियमानुसार व्यक्तिगत मतदाता सूची गोपनीय रहेगी और केवल समग्र आंकड़े प्रकाशित होंगे।",
            attachment_demo_name="BCUP_Privacy_Circular_Demo.pdf",
            is_published=True,
            published_by=bcup_admin.id,
        ),
    ])

    # Historical 2025 Demo Certified Result
    past_tally = TallyRun(
        jurisdiction_id=gba.id,
        election_id=gba_past.id,
        run_label="GBA-2025-RECONCILIATION-SIMULATION",
        run_mode="fictional_simulation_only",
        aggregate_summary={
            "eligible_roll_total_demo": 1850,
            "simulated_turnout_count": 1412,
            "simulated_turnout_percent": 76.32,
            "posts": [
                {
                    "post_title_en": "President",
                    "post_title_hi": "अध्यक्ष",
                    "candidates": [
                        {"name": "Adv. Harishankar Goel (Demo)", "simulated_count": 782},
                        {"name": "Adv. Sunita Bansal (Demo)", "simulated_count": 630},
                    ],
                }
            ],
        },
        discrepancy_count=0,
        reconciliation_notes="Fictional demonstration reconciliation matched 100%.",
        prepared_by_officer_id=gba_scrutiny.id,
    )
    db.add(past_tally)
    db.flush()

    db.add(
        CertifiedResult(
            jurisdiction_id=gba.id,
            election_id=gba_past.id,
            tally_run_id=past_tally.id,
            status="published",
            result_summary=past_tally.aggregate_summary,
            prepared_by_officer_id=gba_scrutiny.id,
            verified_by_officer_id=gba_chief.id,
            certified_by_admin_id=gba_admin.id,
            published_at=now - timedelta(days=30),
        )
    )

    # Current 2026 Draft Tally Run ready for admin reconciliation & dual certification demo
    curr_tally = TallyRun(
        jurisdiction_id=gba.id,
        election_id=gba_elec.id,
        run_label="GBA-2026-DEMO-WORKFLOW-PREVIEW",
        run_mode="fictional_simulation_only",
        aggregate_summary={
            "eligible_roll_total_demo": 2140,
            "simulated_turnout_count": 0,
            "simulated_turnout_percent": 0.0,
            "note": "Pre-poll demonstration workflow pending scrutiny completion.",
        },
        discrepancy_count=0,
        reconciliation_notes="Awaiting completion of open objections & appeals.",
        prepared_by_officer_id=gba_scrutiny.id,
    )
    db.add(curr_tally)

    # Pending dual-control correction request demo
    db.add(
        CorrectionRequest(
            jurisdiction_id=gba.id,
            target_table="advocates",
            target_id=adv_by_email["advocate.rohit@dbes.demo"].id,
            field_name="practice_city",
            previous_value={"value": "Ghaziabad"},
            corrected_value={"value": "Ghaziabad (Civil Lines Chamber)"},
            reason="Typographical standardization requested by advocate with receipt verification.",
            evidence_reference="GBA-CORR-DEMO-01",
            requesting_officer_id=gba_scrutiny.id,
            status="pending",
        )
    )

    db.add(
        BackupRecord(
            backup_label="dbes_demo_initial_baseline",
            storage_location="D:\\DBES\\backups\\baseline_demo.sql",
            checksum_sha256=sha256_hex("dbes_demo_initial_baseline"),
            size_bytes=48210,
            status="verified",
            triggered_by=super_admin.id,
            verified_at=now,
        )
    )

    db.add(
        SystemSetting(
            setting_key="demo_mode_governance",
            jurisdiction_id=None,
            setting_value={"allow_live_voting": False, "require_human_scrutiny": True, "languages": ["en", "hi"]},
            description="Global institutional safety lock prohibiting automated rejections and live ballot casting.",
            updated_by=super_admin.id,
        )
    )

    db.add(
        Notification(
            user_id=user_by_email["advocate.arjun@dbes.demo"].id,
            jurisdiction_id=gba.id,
            category="notice",
            title_en="Nomination Accepted for GBA President (Demo)",
            title_hi="गाज़ियाबाद बार अध्यक्ष पद हेतु नामांकन स्वीकृत (डेमो)",
            body_en="Your fictional candidate profile is published on DBES Public.",
            body_hi="आपकी काल्पनिक प्रत्याशी प्रोफ़ाइल डीबीईएस पब्लिक पोर्टल पर प्रकाशित की गई है।",
        )
    )

    ensure_seven_seat_simulation_seeded(
        db,
        jurisdiction=gba,
        ruleset=gba_rules,
        scrutiny_user=gba_scrutiny,
        admin_user=gba_admin,
    )
    record_security_event(
        db,
        event_type="seed_initialized",
        severity="info",
        user_id=super_admin.id,
        details={"jurisdictions": ["GBA", "BCUP"], "demo_mode": True},
    )
    record_audit_event(
        db,
        actor_user_id=super_admin.id,
        actor_role_snapshot="super_admin",
        jurisdiction_id=None,
        action="demo_dataset_seeded",
        target_type="system",
        payload={"jurisdictions": ["GBA", "BCUP"], "advocates_seeded": len(demo_advocates_spec)},
    )
    db.commit()

    if write_credentials_sheet:
        cred_path = Path(r"D:\DBES\.runtime\LOCAL_DEMO_CREDENTIALS.txt")
        cred_path.parent.mkdir(parents=True, exist_ok=True)
        cred_lines = [
            "DBES LOCAL DEMONSTRATION CREDENTIALS (FICTIONAL DEMO ONLY - DO NOT COMMIT)",
            "==========================================================================",
            f"Advocate Accounts Password : {voter_pw}",
            "  - advocate.arjun@dbes.demo (GBA Verified Candidate)",
            "  - advocate.priya@dbes.demo (GBA Verified Candidate)",
            "  - advocate.rohit@dbes.demo (GBA Under Review)",
            "  - advocate.kavita@dbes.demo (GBA Additional Info Required)",
            "  - advocate.suresh@dbes.demo (GBA Appeal Pending)",
            "  - advocate.nisha@dbes.demo (BCUP Verified Candidate)",
            "  - advocate.manoj@dbes.demo (BCUP Submitted)",
            "",
            f"Scrutiny Officers Password : {officer_pw}",
            f"  - scrutiny.gba@dbes.demo   | TOTP Secret: {gba_scr_totp}",
            f"  - chief.gba@dbes.demo      | TOTP Secret: {gba_chief_totp}",
            f"  - scrutiny.bcup@dbes.demo  | TOTP Secret: {bcup_scr_totp}",
            "",
            f"Admins & Auditors Password : {admin_pw}",
            f"  - admin.gba@dbes.demo      | TOTP Secret: {gba_admin_totp}",
            f"  - admin.bcup@dbes.demo     | TOTP Secret: {bcup_admin_totp}",
            f"  - auditor.gba@dbes.demo    | TOTP Secret: {gba_aud_totp}",
            f"  - superadmin@dbes.demo     | TOTP Secret: {sa_totp}",
        ]
        cred_path.write_text("\n".join(cred_lines) + "\n", encoding="utf-8")

    return {"already_seeded": False, "gba_id": str(gba.id), "bcup_id": str(bcup.id)}


if __name__ == "__main__":
    with db_session_scope() as session:
        result = seed_all(session, write_credentials_sheet=True)
        print("DBES seed result:", result)
