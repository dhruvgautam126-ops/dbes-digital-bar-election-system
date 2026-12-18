"""Jurisdiction metadata and versioned ruleset endpoints."""

import uuid

from fastapi import APIRouter, Depends, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.audit_chain import record_audit_event
from app.core.exceptions import DBESError
from app.core.rbac import AuthContext, enforce_jurisdiction_permission, get_current_context
from app.database import get_db
from app.jurisdictions.models import ElectionRuleset, Jurisdiction
from app.jurisdictions.schemas import JurisdictionOut, RulesetCreateRequest, RulesetOut

router = APIRouter(prefix="/jurisdictions", tags=["Jurisdictions & Rulesets"])


@router.get("/", response_model=list[JurisdictionOut])
def list_jurisdictions(db: Session = Depends(get_db)):
    rows = db.execute(select(Jurisdiction).where(Jurisdiction.is_active.is_(True)).order_by(Jurisdiction.code)).scalars().all()
    return [
        JurisdictionOut(
            id=j.id,
            code=j.code,
            name_en=j.name_en,
            name_hi=j.name_hi,
            jurisdiction_type=j.jurisdiction_type,
            state=j.state,
            district=j.district,
            statutory_reference_note=j.statutory_reference_note,
            description_en=j.description_en,
            description_hi=j.description_hi,
            is_active=j.is_active,
        )
        for j in rows
    ]


@router.get("/{jurisdiction_id}/rulesets", response_model=list[RulesetOut])
def list_rulesets(
    jurisdiction_id: uuid.UUID,
    ctx: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    enforce_jurisdiction_permission(
        ctx, db, permission="jurisdiction:read_rulesets", jurisdiction_id=jurisdiction_id, require_mfa=False
    )
    rows = db.execute(
        select(ElectionRuleset)
        .where(ElectionRuleset.jurisdiction_id == jurisdiction_id)
        .order_by(ElectionRuleset.version.desc())
    ).scalars().all()
    return [RulesetOut.model_validate(r, from_attributes=True) for r in rows]


@router.post("/{jurisdiction_id}/rulesets", response_model=RulesetOut, status_code=status.HTTP_201_CREATED)
def create_ruleset_version(
    jurisdiction_id: uuid.UUID,
    body: RulesetCreateRequest,
    ctx: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    """Append a new ruleset version without mutating historical ruleset records."""
    enforce_jurisdiction_permission(
        ctx, db, permission="elections:configure", jurisdiction_id=jurisdiction_id
    )
    jur = db.execute(select(Jurisdiction).where(Jurisdiction.id == jurisdiction_id)).scalar_one_or_none()
    if not jur:
        raise DBESError(status_code=404, code="jurisdiction_not_found", message_en="Jurisdiction not found.")

    max_ver = db.execute(
        select(func.coalesce(func.max(ElectionRuleset.version), 0)).where(
            ElectionRuleset.jurisdiction_id == jurisdiction_id
        )
    ).scalar_one()

    prev_rulesets = db.execute(
        select(ElectionRuleset).where(
            ElectionRuleset.jurisdiction_id == jurisdiction_id,
            ElectionRuleset.is_active.is_(True),
        )
    ).scalars().all()
    for pr in prev_rulesets:
        pr.is_active = False

    ruleset = ElectionRuleset(
        jurisdiction_id=jurisdiction_id,
        version=max_ver + 1,
        title_en=body.title_en,
        title_hi=body.title_hi,
        min_practice_years_voter=body.min_practice_years_voter,
        min_practice_years_candidate=body.min_practice_years_candidate,
        requires_cop=body.requires_cop,
        requires_bar_dues_clearance=body.requires_bar_dues_clearance,
        public_roll_publication_allowed=body.public_roll_publication_allowed,
        public_roll_fields=body.public_roll_fields,
        nomination_proposer_count=body.nomination_proposer_count,
        nomination_seconder_count=body.nomination_seconder_count,
        security_deposit_demo_inr=body.security_deposit_demo_inr,
        objection_window_hours=body.objection_window_hours,
        appeal_window_hours=body.appeal_window_hours,
        require_dual_certification=body.require_dual_certification,
        rule_notes_en=body.rule_notes_en,
        rule_notes_hi=body.rule_notes_hi,
        is_active=True,
    )
    db.add(ruleset)
    db.flush()

    record_audit_event(
        db,
        actor_user_id=ctx.user.id,
        actor_role_snapshot=ctx.role_snapshot(),
        jurisdiction_id=jurisdiction_id,
        action="ruleset_version_created",
        target_type="election_ruleset",
        target_id=ruleset.id,
        payload={"version": ruleset.version, "title": ruleset.title_en},
        ip_address=ctx.ip_address,
        request_id=ctx.request_id,
    )
    db.commit()
    return RulesetOut.model_validate(ruleset, from_attributes=True)
