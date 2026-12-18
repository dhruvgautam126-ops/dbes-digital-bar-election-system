"""Strictly privacy-filtered unauthenticated APIs for DBES Public Portal.

PRIVACY INVARIANT:
Never exposes advocate emails, phone numbers, chamber addresses, uploaded documents,
internal scrutiny notes, automated discrepancy flags, or confidential complaints.
"""

import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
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
    items = [
        {
            "roll_serial_number": r.roll_serial_number,
            "public_display_name": r.public_display_name,
            "masked_enrollment_ref": r.masked_enrollment_ref,
            "eligibility_state": r.eligibility_state,
            "is_demo": r.is_demo,
        }
        for r in rows
    ]
    res = build_paginated_response(items, total, params)
    res.update({"election_id": election.id, "roll_published": True, "approved_count": approved_total})
    return res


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
