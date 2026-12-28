"""Strictly privacy-filtered unauthenticated APIs for DBES Public Portal.

PRIVACY INVARIANT:
Never exposes advocate emails, phone numbers, chamber addresses, uploaded documents,
internal scrutiny notes, automated discrepancy flags, or confidential complaints.
"""

from pathlib import Path
import uuid

from fastapi import APIRouter, Depends, Query
from fastapi.responses import FileResponse
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.candidates.models import Candidate
from app.core.exceptions import DBESError
from app.core.i18n import DEMO_DISCLAIMER
from app.core.pagination import PageParams, build_paginated_response
from app.database import get_db
from app.elections.models import Election, ElectoralRollEntry, PublicNotice
from app.jurisdictions.models import ElectionRuleset, Jurisdiction
from app.results.models import CertifiedResult

router = APIRouter(prefix="/public", tags=["DBES Public Portal (Privacy-Filtered)"])

_LOCAL_PHOTO_DIR = Path(__file__).resolve().parents[3] / ".runtime" / "member_photos"


def _has_member_profiles_table(db: Session) -> bool:
    return bool(
        db.execute(
            text(
                "SELECT EXISTS (SELECT 1 FROM information_schema.tables "
                "WHERE table_schema = 'public' AND table_name = 'member_profiles')"
            )
        ).scalar()
    )


@router.get("/overview")
def get_public_overview(db: Session = Depends(get_db)):
    jurisdictions = db.execute(
        select(Jurisdiction).where(Jurisdiction.is_active.is_(True)).order_by(Jurisdiction.code.asc())
    ).scalars().all()

    items = []
    for j in jurisdictions:
        elections_count = db.execute(
            select(func.count(Election.id)).where(Election.jurisdiction_id == j.id)
        ).scalar_one()
        approved_candidates = db.execute(
            select(func.count(Candidate.id)).where(
                Candidate.jurisdiction_id == j.id,
                Candidate.public_profile_approved.is_(True),
                Candidate.status == "approved",
            )
        ).scalar_one()
        approved_roll_count = db.execute(
            select(func.count(ElectoralRollEntry.id)).where(
                ElectoralRollEntry.jurisdiction_id == j.id,
                ElectoralRollEntry.roll_status == "approved",
            )
        ).scalar_one()
        ruleset = db.execute(
            select(ElectionRuleset).where(
                ElectionRuleset.jurisdiction_id == j.id, ElectionRuleset.is_active.is_(True)
            )
        ).scalar_one_or_none()
        items.append(
            {
                "id": j.id,
                "code": j.code,
                "name_en": j.name_en,
                "name_hi": j.name_hi,
                "jurisdiction_type": j.jurisdiction_type,
                "description_en": j.description_en,
                "description_hi": j.description_hi,
                "elections_count": elections_count,
                "approved_candidates_count": approved_candidates,
                "approved_roll_count": approved_roll_count,
                "public_roll_publication_allowed": ruleset.public_roll_publication_allowed if ruleset else False,
            }
        )

    return {
        "demo_mode": True,
        "live_voting_enabled": False,
        "disclaimer": DEMO_DISCLAIMER,
        "jurisdictions": items,
    }


@router.get("/elections")
def get_public_elections(
    jurisdiction_code: str | None = Query(default=None),
    db: Session = Depends(get_db),
):
    stmt = (
        select(Election, Jurisdiction)
        .join(Jurisdiction, Jurisdiction.id == Election.jurisdiction_id)
        .where(Election.status != "draft")
    )
    if jurisdiction_code:
        stmt = stmt.where(Jurisdiction.code == jurisdiction_code.upper())
    rows = db.execute(stmt.order_by(Election.election_year.desc())).all()
    return [
        {
            "id": e.id,
            "code": e.code,
            "jurisdiction_id": j.id,
            "jurisdiction_code": j.code,
            "jurisdiction_name_en": j.name_en,
            "jurisdiction_name_hi": j.name_hi,
            "title_en": e.title_en,
            "title_hi": e.title_hi,
            "description_en": e.description_en,
            "description_hi": e.description_hi,
            "election_year": e.election_year,
            "status": e.status,
            "schedule_events": e.schedule_events or [],
            "posts_config": e.posts_config or [],
            "is_demo": e.is_demo,
        }
        for e, j in rows
    ]


@router.get("/notices")
def get_public_notices(
    jurisdiction_code: str | None = Query(default=None),
    notice_type: str | None = Query(default=None),
    search: str | None = Query(default=None, max_length=100),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    params = PageParams(page=page, page_size=page_size)
    stmt = (
        select(PublicNotice, Jurisdiction)
        .join(Jurisdiction, Jurisdiction.id == PublicNotice.jurisdiction_id)
        .where(PublicNotice.is_published.is_(True))
    )
    if jurisdiction_code:
        stmt = stmt.where(Jurisdiction.code == jurisdiction_code.upper())
    if notice_type:
        stmt = stmt.where(PublicNotice.notice_type == notice_type)
    if search:
        term = f"%{search.strip()}%"
        stmt = stmt.where(
            (PublicNotice.title_en.ilike(term))
            | (PublicNotice.title_hi.ilike(term))
            | (PublicNotice.notice_number.ilike(term))
        )

    total = db.execute(select(func.count()).select_from(stmt.subquery())).scalar_one()
    rows = db.execute(
        stmt.order_by(PublicNotice.published_at.desc()).offset(params.offset).limit(params.page_size)
    ).all()
    items = [
        {
            "id": n.id,
            "jurisdiction_code": j.code,
            "jurisdiction_name_en": j.name_en,
            "jurisdiction_name_hi": j.name_hi,
            "notice_number": n.notice_number,
            "notice_type": n.notice_type,
            "title_en": n.title_en,
            "title_hi": n.title_hi,
            "body_en": n.body_en,
            "body_hi": n.body_hi,
            "attachment_demo_name": n.attachment_demo_name,
            "published_at": n.published_at,
        }
        for n, j in rows
    ]
    return build_paginated_response(items, total, params)


@router.get("/candidates")
def get_public_candidates(
    jurisdiction_code: str | None = Query(default=None),
    election_id: uuid.UUID | None = Query(default=None),
    post_code: str | None = Query(default=None),
    search: str | None = Query(default=None, max_length=100),
    db: Session = Depends(get_db),
):
    stmt = (
        select(Candidate, Jurisdiction, Election)
        .join(Jurisdiction, Jurisdiction.id == Candidate.jurisdiction_id)
        .join(Election, Election.id == Candidate.election_id)
        .where(Candidate.public_profile_approved.is_(True), Candidate.status == "approved")
    )
    if jurisdiction_code:
        stmt = stmt.where(Jurisdiction.code == jurisdiction_code.upper())
    if election_id:
        stmt = stmt.where(Candidate.election_id == election_id)
    if post_code:
        stmt = stmt.where(Candidate.post_code == post_code.upper())
    if search:
        term = f"%{search.strip()}%"
        stmt = stmt.where(
            (Candidate.display_name_en.ilike(term))
            | (Candidate.post_title_en.ilike(term))
            | (Candidate.manifesto_summary_en.ilike(term))
        )
    rows = db.execute(stmt.order_by(Candidate.post_code.asc(), Candidate.ballot_serial_demo.asc())).all()
    return [
        {
            "id": c.id,
            "jurisdiction_code": j.code,
            "election_id": e.id,
            "election_code": e.code,
            "post_code": c.post_code,
            "post_title_en": c.post_title_en,
            "post_title_hi": c.post_title_hi,
            "display_name_en": c.display_name_en,
            "display_name_hi": c.display_name_hi,
            "ballot_serial_demo": c.ballot_serial_demo,
            "manifesto_summary_en": c.manifesto_summary_en,
            "manifesto_summary_hi": c.manifesto_summary_hi,
            "is_demo": c.is_demo,
        }
        for c, j, e in rows
    ]


@router.get("/voter-roll/{election_id}")
def get_public_authorized_voter_roll(
    election_id: uuid.UUID,
    search: str | None = Query(default=None, max_length=100),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    db: Session = Depends(get_db),
):
    """Publish authorized voter roll extracts ONLY when permitted by the jurisdiction ruleset."""
    election = db.execute(select(Election).where(Election.id == election_id)).scalar_one_or_none()
    if not election:
        raise DBESError(status_code=404, code="election_not_found", message_en="Election not found.")

    ruleset = db.execute(select(ElectionRuleset).where(ElectionRuleset.id == election.ruleset_id)).scalar_one()
    approved_total = db.execute(
        select(func.count(ElectoralRollEntry.id)).where(
            ElectoralRollEntry.election_id == election.id,
            ElectoralRollEntry.roll_status == "approved",
        )
    ).scalar_one()

    if not ruleset.public_roll_publication_allowed:
        return {
            "election_id": election.id,
            "roll_published": False,
            "approved_count": approved_total,
            "privacy_notice_en": (
                "Per jurisdiction ruleset, individual roll entries are restricted and not publicly published; "
                "only verified aggregate counts are displayed."
            ),
            "privacy_notice_hi": (
                "क्षेत्राधिकार नियमों के अनुसार, व्यक्तिगत मतदाता सूची प्रविष्टियाँ सार्वजनिक रूप से प्रकाशित नहीं हैं।"
            ),
            "items": [],
            "total": 0,
            "page": 1,
            "page_size": page_size,
            "total_pages": 1,
        }

    params = PageParams(page=page, page_size=page_size)
    stmt = select(ElectoralRollEntry).where(
        ElectoralRollEntry.election_id == election.id,
        ElectoralRollEntry.roll_status == "approved",
    )
    if search:
        term = f"%{search.strip()}%"
        stmt = stmt.where(
            (ElectoralRollEntry.public_display_name.ilike(term))
            | (ElectoralRollEntry.roll_serial_number.ilike(term))
        )

    total = db.execute(select(func.count()).select_from(stmt.subquery())).scalar_one()
    rows = db.execute(
        stmt.order_by(ElectoralRollEntry.roll_serial_number.asc())
        .offset(params.offset)
        .limit(params.page_size)
    ).scalars().all()

    profile_by_serial: dict[str, dict] = {}
    if rows and _has_member_profiles_table(db):
        serials = [r.roll_serial_number for r in rows]
        prof_rows = db.execute(
            text(
                """
                SELECT roll_serial_number, block_code, chamber_no, ledger_no, cop_number,
                       relation_type, guardian_name, photo_filename
                FROM member_profiles
                WHERE roll_serial_number = ANY(:serials)
                """
            ),
            {"serials": serials},
        ).mappings().all()
        profile_by_serial = {p["roll_serial_number"]: dict(p) for p in prof_rows}

    items = []
    for r in rows:
        mp = profile_by_serial.get(r.roll_serial_number)
        has_photo = bool(mp and mp.get("photo_filename") and (_LOCAL_PHOTO_DIR / mp["photo_filename"]).exists())
        items.append(
            {
                "roll_serial_number": r.roll_serial_number,
                "public_display_name": r.public_display_name,
                "masked_enrollment_ref": r.masked_enrollment_ref,
                "eligibility_state": r.eligibility_state,
                "is_demo": r.is_demo,
                "block_code": mp["block_code"] if mp else None,
                "chamber_no": mp["chamber_no"] if mp else None,
                "ledger_no": mp["ledger_no"] if mp else None,
                "cop_number": mp["cop_number"] if mp else None,
                "relation_type": mp["relation_type"] if mp else None,
                "guardian_name": mp["guardian_name"] if mp else None,
                "has_photo": has_photo,
                "photo_url": f"/api/v1/public/member-photos/{r.roll_serial_number}" if has_photo else None,
            }
        )
    res = build_paginated_response(items, total, params)
    res.update({"election_id": election.id, "roll_published": True, "approved_count": approved_total})
    return res


@router.get("/member-profiles/{roll_serial_number}")
def get_public_member_profile(
    roll_serial_number: str,
    db: Session = Depends(get_db),
):
    """Privacy-filtered public directory profile card for a verified roll member.

    NEVER returns raw mobile number, full residential address, or email address.
    """
    entry = db.execute(
        select(ElectoralRollEntry).where(
            ElectoralRollEntry.roll_serial_number == roll_serial_number.strip(),
            ElectoralRollEntry.roll_status == "approved",
        )
    ).scalar_one_or_none()
    if not entry:
        raise DBESError(status_code=404, code="member_profile_not_found", message_en="Member roll profile not found.")

    mp = None
    if _has_member_profiles_table(db):
        row = db.execute(
            text(
                """
                SELECT roll_serial_number, block_code, pdf_serial_no, source_pdf_name, source_page_no,
                       source_generated_on, chamber_no, relation_type, guardian_name, ledger_no,
                       cop_number, voter_status_pdf, photo_filename
                FROM member_profiles
                WHERE roll_serial_number = :serial
                """
            ),
            {"serial": entry.roll_serial_number},
        ).mappings().first()
        mp = dict(row) if row else None

    has_photo = bool(mp and mp.get("photo_filename") and (_LOCAL_PHOTO_DIR / mp["photo_filename"]).exists())
    return {
        "roll_serial_number": entry.roll_serial_number,
        "public_display_name": entry.public_display_name,
        "masked_enrollment_ref": entry.masked_enrollment_ref,
        "eligibility_state": entry.eligibility_state,
        "block_code": mp["block_code"] if mp else None,
        "pdf_serial_no": mp["pdf_serial_no"] if mp else None,
        "chamber_no": mp["chamber_no"] if mp else None,
        "relation_type": mp["relation_type"] if mp else None,
        "guardian_name": mp["guardian_name"] if mp else None,
        "ledger_no": mp["ledger_no"] if mp else None,
        "cop_number": mp["cop_number"] if mp else None,
        "voter_status_pdf": mp["voter_status_pdf"] if mp else "Active",
        "source_pdf_name": mp["source_pdf_name"] if mp else None,
        "source_page_no": mp["source_page_no"] if mp else None,
        "source_generated_on": mp["source_generated_on"] if mp else None,
        "has_photo": has_photo,
        "photo_url": f"/api/v1/public/member-photos/{entry.roll_serial_number}" if has_photo else None,
        "privacy_notice_en": (
            "Full mobile number and residential address are restricted to the authenticated Advocate "
            "and MFA-verified Scrutiny Officers."
        ),
    }


@router.get("/member-photos/{roll_serial_number}")
def get_public_member_photo(
    roll_serial_number: str,
    db: Session = Depends(get_db),
):
    """Serve locally extracted member photo when present in gitignored .runtime/member_photos."""
    if not _has_member_profiles_table(db):
        raise DBESError(status_code=404, code="member_photo_not_found", message_en="Photo not available.")
    row = db.execute(
        text(
            "SELECT photo_filename, photo_mime_type FROM member_profiles WHERE roll_serial_number = :serial"
        ),
        {"serial": roll_serial_number.strip()},
    ).mappings().first()
    if not row or not row["photo_filename"]:
        raise DBESError(status_code=404, code="member_photo_not_found", message_en="Photo not available.")
    base_dir = _LOCAL_PHOTO_DIR.resolve()
    file_path = (base_dir / Path(row["photo_filename"]).name).resolve()
    if base_dir not in file_path.parents or not file_path.exists():
        raise DBESError(status_code=404, code="member_photo_not_found", message_en="Photo file missing.")
    return FileResponse(path=file_path, media_type=row["photo_mime_type"] or "image/jpeg")


@router.get("/results")
def get_public_certified_results(
    jurisdiction_code: str | None = Query(default=None),
    db: Session = Depends(get_db),
):
    """Return ONLY published certified demonstration results & aggregate turnout simulation."""
    stmt = (
        select(CertifiedResult, Election, Jurisdiction)
        .join(Election, Election.id == CertifiedResult.election_id)
        .join(Jurisdiction, Jurisdiction.id == CertifiedResult.jurisdiction_id)
        .where(CertifiedResult.status == "published")
    )
    if jurisdiction_code:
        stmt = stmt.where(Jurisdiction.code == jurisdiction_code.upper())
    rows = db.execute(stmt.order_by(CertifiedResult.published_at.desc())).all()
    return [
        {
            "id": res.id,
            "jurisdiction_code": j.code,
            "jurisdiction_name_en": j.name_en,
            "jurisdiction_name_hi": j.name_hi,
            "election_id": e.id,
            "election_code": e.code,
            "election_title_en": e.title_en,
            "election_title_hi": e.title_hi,
            "election_year": e.election_year,
            "status": res.status,
            "result_summary": res.result_summary,
            "disclaimer_en": res.disclaimer_en,
            "disclaimer_hi": res.disclaimer_hi,
            "published_at": res.published_at,
        }
        for res, e, j in rows
    ]
