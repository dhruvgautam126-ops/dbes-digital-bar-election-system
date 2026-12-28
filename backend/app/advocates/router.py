"""Advocate self-service profile, fictional demo documents, and scoped scrutiny views."""

from datetime import datetime, timezone
from pathlib import Path
import uuid

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.advocates.models import Advocate, AdvocateDocument
from app.advocates.schemas import (
    AdvocateDocumentOut,
    AdvocateOut,
    AdvocateProfileUpdate,
    DocumentReviewRequest,
    MemberProfileOut,
)
from app.auth.models import User
from app.config import get_settings
from app.core.audit_chain import record_audit_event
from app.core.exceptions import DBESError
from app.core.i18n import get_status_label
from app.core.pagination import PageParams, build_paginated_response
from app.core.rbac import AuthContext, enforce_jurisdiction_permission, get_current_context
from app.core.security import mask_phone_number, sanitize_text, sha256_hex
from app.database import get_db
from app.jurisdictions.models import Jurisdiction

router = APIRouter(prefix="/advocates", tags=["Advocates & Demo Documents"])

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


def _load_member_profile(db: Session, advocate_id: uuid.UUID) -> MemberProfileOut | None:
    if not _has_member_profiles_table(db):
        return None
    row = db.execute(
        text(
            """
            SELECT roll_serial_number, block_code, pdf_serial_no, source_pdf_name, source_page_no,
                   source_generated_on, chamber_no, relation_type, guardian_name, enrollment_number,
                   ledger_no, cop_number, address_full, mobile_raw, voter_status_pdf, photo_filename
            FROM member_profiles
            WHERE advocate_id = :adv_id
            """
        ),
        {"adv_id": str(advocate_id)},
    ).mappings().first()
    if not row:
        return None
    has_photo = bool(row["photo_filename"] and (_LOCAL_PHOTO_DIR / row["photo_filename"]).exists())
    return MemberProfileOut(
        roll_serial_number=row["roll_serial_number"],
        block_code=row["block_code"],
        pdf_serial_no=row["pdf_serial_no"],
        source_pdf_name=row["source_pdf_name"],
        source_page_no=row["source_page_no"],
        source_generated_on=row["source_generated_on"],
        chamber_no=row["chamber_no"],
        relation_type=row["relation_type"],
        guardian_name=row["guardian_name"],
        enrollment_number=row["enrollment_number"],
        ledger_no=row["ledger_no"],
        cop_number=row["cop_number"],
        address_full=row["address_full"],
        mobile_raw=row["mobile_raw"],
        voter_status_pdf=row["voter_status_pdf"],
        has_photo=has_photo,
        photo_url=f"/api/v1/advocates/{advocate_id}/photo" if has_photo else None,
    )

ALLOWED_DOC_TYPES = {
    "enrollment_certificate",
    "cop_certificate",
    "id_card_demo",
    "residence_declaration_demo",
    "bar_dues_receipt_demo",
}
ALLOWED_EXTENSIONS = {".pdf", ".png", ".jpg", ".jpeg", ".txt"}


def _serialize_advocate(db: Session, adv: Advocate, include_docs: bool = True) -> AdvocateOut:
    user = db.execute(select(User).where(User.id == adv.user_id)).scalar_one()
    jur = db.execute(select(Jurisdiction).where(Jurisdiction.id == adv.primary_jurisdiction_id)).scalar_one()
    docs = []
    if include_docs:
        doc_rows = db.execute(
            select(AdvocateDocument)
            .where(AdvocateDocument.advocate_id == adv.id)
            .order_by(AdvocateDocument.uploaded_at.desc())
        ).scalars().all()
        docs = [AdvocateDocumentOut.model_validate(d, from_attributes=True) for d in doc_rows]

    return AdvocateOut(
        id=adv.id,
        user_id=adv.user_id,
        full_name=user.full_name,
        full_name_hi=user.full_name_hi,
        email=user.email,
        phone_masked=user.phone_masked,
        primary_jurisdiction_id=jur.id,
        jurisdiction_code=jur.code,
        jurisdiction_name_en=jur.name_en,
        jurisdiction_name_hi=jur.name_hi,
        bar_enrollment_number=adv.bar_enrollment_number,
        state_bar_code=adv.state_bar_code,
        cop_number=adv.cop_number,
        enrollment_year=adv.enrollment_year,
        practice_city=adv.practice_city,
        chamber_address_demo=adv.chamber_address_demo,
        bar_dues_cleared_demo=adv.bar_dues_cleared_demo,
        cop_valid_demo=adv.cop_valid_demo,
        bio_en=adv.bio_en,
        bio_hi=adv.bio_hi,
        verification_status=adv.verification_status,
        verification_label=get_status_label(adv.verification_status),
        eligibility_status=adv.eligibility_status,
        eligibility_label=get_status_label(adv.eligibility_status),
        status_note=adv.status_note,
        accessibility_high_contrast=adv.accessibility_high_contrast,
        accessibility_font_scale=adv.accessibility_font_scale,
        is_demo_record=adv.is_demo_record,
        member_profile=_load_member_profile(db, adv.id),
        documents=docs,
        created_at=adv.created_at,
        updated_at=adv.updated_at,
    )


@router.get("/me", response_model=AdvocateOut)
def get_my_advocate_profile(
    ctx: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    adv = db.execute(select(Advocate).where(Advocate.user_id == ctx.user.id)).scalar_one_or_none()
    if not adv:
        raise DBESError(
            status_code=404,
            code="advocate_profile_not_found",
            message_en="No advocate profile is linked to this account.",
        )
    return _serialize_advocate(db, adv, include_docs=True)


@router.patch("/me", response_model=AdvocateOut)
def update_my_advocate_profile(
    body: AdvocateProfileUpdate,
    ctx: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    adv = db.execute(select(Advocate).where(Advocate.user_id == ctx.user.id)).scalar_one_or_none()
    if not adv:
        raise DBESError(status_code=404, code="advocate_profile_not_found", message_en="Advocate profile not found.")

    changes = {}
    if body.full_name is not None:
        ctx.user.full_name = sanitize_text(body.full_name) or ctx.user.full_name
        changes["full_name"] = ctx.user.full_name
    if body.full_name_hi is not None:
        ctx.user.full_name_hi = sanitize_text(body.full_name_hi)
        changes["full_name_hi"] = ctx.user.full_name_hi
    if body.email is not None:
        cleaned_email = body.email.strip().lower()
        if "@" not in cleaned_email or "." not in cleaned_email.split("@", 1)[-1]:
            raise DBESError(status_code=400, code="invalid_email", message_en="Invalid email address format.")
        taken = db.execute(
            select(User).where(User.email == cleaned_email, User.id != ctx.user.id)
        ).scalar_one_or_none()
        if taken:
            raise DBESError(status_code=409, code="email_already_registered", message_en="Email already in use.")
        ctx.user.email = cleaned_email
        changes["email"] = cleaned_email
    if body.phone_number_demo is not None:
        ctx.user.phone_masked = mask_phone_number(body.phone_number_demo)
        changes["phone_masked"] = ctx.user.phone_masked

    for field in (
        "practice_city",
        "chamber_address_demo",
        "cop_number",
        "cop_valid_demo",
        "bar_dues_cleared_demo",
        "bio_en",
        "bio_hi",
        "accessibility_high_contrast",
        "accessibility_font_scale",
    ):
        val = getattr(body, field)
        if val is not None:
            clean_val = sanitize_text(val) if isinstance(val, str) else val
            setattr(adv, field, clean_val)
            changes[field] = clean_val

    if "cop_number" in changes and adv.verification_status == "verified":
        adv.verification_status = "under_review"
        adv.status_note = "CoP reference updated by advocate; awaiting re-verification by scrutiny officer."

    record_audit_event(
        db,
        actor_user_id=ctx.user.id,
        actor_role_snapshot=ctx.role_snapshot(),
        jurisdiction_id=adv.primary_jurisdiction_id,
        action="advocate_profile_updated",
        target_type="advocate",
        target_id=adv.id,
        payload={"changed_fields": sorted(changes.keys())},
        ip_address=ctx.ip_address,
        request_id=ctx.request_id,
    )
    db.commit()
    return _serialize_advocate(db, adv, include_docs=True)


@router.post("/me/documents", response_model=AdvocateDocumentOut, status_code=status.HTTP_201_CREATED)
async def upload_fictional_demo_document(
    document_type: str = Form(...),
    is_fictional_demo: bool = Form(True),
    file: UploadFile = File(...),
    ctx: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    """Upload a fictional demonstration file only (real personal documents prohibited)."""
    if not is_fictional_demo:
        raise DBESError(
            status_code=400,
            code="fictional_demo_required",
            message_en="Only fictional demonstration documents are permitted in DBES development mode.",
        )
    if document_type not in ALLOWED_DOC_TYPES:
        raise DBESError(
            status_code=400,
            code="invalid_document_type",
            message_en=f"Document type must be one of: {', '.join(sorted(ALLOWED_DOC_TYPES))}",
        )

    adv = db.execute(select(Advocate).where(Advocate.user_id == ctx.user.id)).scalar_one_or_none()
    if not adv:
        raise DBESError(status_code=404, code="advocate_profile_not_found", message_en="Advocate profile not found.")

    orig_name = Path(file.filename or "demo_document.txt").name
    ext = Path(orig_name).suffix.lower() or ".txt"
    if ext not in ALLOWED_EXTENSIONS:
        raise DBESError(
            status_code=400,
            code="unsupported_file_extension",
            message_en=f"Allowed demo extensions: {', '.join(sorted(ALLOWED_EXTENSIONS))}",
        )

    raw_bytes = await file.read()
    settings = get_settings()
    max_bytes = settings.dbes_max_upload_size_mb * 1024 * 1024
    if len(raw_bytes) == 0 or len(raw_bytes) > max_bytes:
        raise DBESError(
            status_code=400,
            code="invalid_file_size",
            message_en=f"File size must be between 1 byte and {settings.dbes_max_upload_size_mb} MB.",
        )

    storage_dir = Path(settings.dbes_demo_storage_dir) / str(adv.primary_jurisdiction_id)
    storage_dir.mkdir(parents=True, exist_ok=True)
    storage_key = f"{adv.id}_{uuid.uuid4().hex}{ext}"
    (storage_dir / storage_key).write_bytes(raw_bytes)

    doc = AdvocateDocument(
        advocate_id=adv.id,
        jurisdiction_id=adv.primary_jurisdiction_id,
        document_type=document_type,
        original_filename=orig_name[:255],
        storage_key=storage_key,
        sha256_checksum=sha256_hex(raw_bytes),
        mime_type=(file.content_type or "application/octet-stream")[:100],
        file_size_bytes=len(raw_bytes),
        is_fictional_demo=True,
        review_status="pending",
    )
    db.add(doc)
    if adv.verification_status in ("submitted", "additional_info_required"):
        adv.verification_status = "under_review"
        adv.status_note = "Demo document uploaded; queued for authorized human scrutiny."

    db.flush()
    record_audit_event(
        db,
        actor_user_id=ctx.user.id,
        actor_role_snapshot=ctx.role_snapshot(),
        jurisdiction_id=adv.primary_jurisdiction_id,
        action="demo_document_uploaded",
        target_type="advocate_document",
        target_id=doc.id,
        payload={"document_type": document_type, "sha256": doc.sha256_checksum},
        ip_address=ctx.ip_address,
        request_id=ctx.request_id,
    )
    db.commit()
    return AdvocateDocumentOut.model_validate(doc, from_attributes=True)


@router.get("/documents/{document_id}/download")
def download_fictional_demo_document(
    document_id: uuid.UUID,
    ctx: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    """Download/view an uploaded fictional demo paper (owner or jurisdiction-scoped officer only)."""
    doc = db.execute(select(AdvocateDocument).where(AdvocateDocument.id == document_id)).scalar_one_or_none()
    if not doc:
        raise DBESError(status_code=404, code="document_not_found", message_en="Document not found.")

    adv = db.execute(select(Advocate).where(Advocate.id == doc.advocate_id)).scalar_one()
    if adv.user_id != ctx.user.id:
        enforce_jurisdiction_permission(
            ctx, db, permission="advocates:read_restricted", jurisdiction_id=doc.jurisdiction_id
        )

    settings = get_settings()
    base_dir = Path(settings.dbes_demo_storage_dir).resolve()
    file_path = (base_dir / str(doc.jurisdiction_id) / Path(doc.storage_key).name).resolve()
    if base_dir not in file_path.parents or not file_path.exists():
        raise DBESError(status_code=404, code="document_file_missing", message_en="Demo file missing from storage.")

    return FileResponse(
        path=file_path,
        media_type=doc.mime_type,
        filename=doc.original_filename,
        content_disposition_type="inline",
    )


@router.get("/")
def list_advocates(
    jurisdiction_id: uuid.UUID | None = Query(default=None),
    verification_status: str | None = Query(default=None),
    eligibility_status: str | None = Query(default=None),
    block_code: str | None = Query(default=None, max_length=16),
    search: str | None = Query(default=None, max_length=100),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    ctx: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    """List advocate records strictly scoped by officer/admin jurisdiction authorization."""
    enforce_jurisdiction_permission(
        ctx, db, permission="advocates:read_restricted", jurisdiction_id=jurisdiction_id
    )
    params = PageParams(page=page, page_size=page_size)
    stmt = select(Advocate).join(User, User.id == Advocate.user_id)

    if jurisdiction_id is not None:
        stmt = stmt.where(Advocate.primary_jurisdiction_id == jurisdiction_id)
    elif not ctx.is_global_admin:
        stmt = stmt.where(Advocate.primary_jurisdiction_id.in_(ctx.allowed_jurisdictions))

    if verification_status:
        stmt = stmt.where(Advocate.verification_status == verification_status)
    if eligibility_status:
        stmt = stmt.where(Advocate.eligibility_status == eligibility_status)
    if block_code and _has_member_profiles_table(db):
        matched_ids = [
            r[0]
            for r in db.execute(
                text("SELECT advocate_id FROM member_profiles WHERE upper(block_code) = :blk"),
                {"blk": block_code.strip().upper()},
            ).all()
        ]
        if matched_ids:
            stmt = stmt.where(Advocate.id.in_(matched_ids))
        else:
            return build_paginated_response([], 0, params)
    if search:
        term = f"%{search.strip()}%"
        stmt = stmt.where(
            (User.full_name.ilike(term))
            | (Advocate.bar_enrollment_number.ilike(term))
            | (Advocate.practice_city.ilike(term))
            | (Advocate.chamber_address_demo.ilike(term))
        )

    total = db.execute(select(func.count()).select_from(stmt.subquery())).scalar_one()
    rows = db.execute(
        stmt.order_by(Advocate.created_at.desc()).offset(params.offset).limit(params.page_size)
    ).scalars().all()
    items = [_serialize_advocate(db, a, include_docs=True).model_dump() for a in rows]
    return build_paginated_response(items, total, params)


@router.get("/{advocate_id}/photo")
def get_advocate_member_photo(
    advocate_id: uuid.UUID,
    ctx: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    """Serve extracted member photo strictly to owner or jurisdiction-scoped Scrutiny Officer."""
    adv = db.execute(select(Advocate).where(Advocate.id == advocate_id)).scalar_one_or_none()
    if not adv:
        raise DBESError(status_code=404, code="advocate_not_found", message_en="Advocate record not found.")
    if adv.user_id != ctx.user.id:
        enforce_jurisdiction_permission(
            ctx, db, permission="advocates:read_restricted", jurisdiction_id=adv.primary_jurisdiction_id
        )
    if not _has_member_profiles_table(db):
        raise DBESError(status_code=404, code="member_photo_not_found", message_en="Photo not available.")
    row = db.execute(
        text("SELECT photo_filename, photo_mime_type FROM member_profiles WHERE advocate_id = :adv_id"),
        {"adv_id": str(advocate_id)},
    ).mappings().first()
    if not row or not row["photo_filename"]:
        raise DBESError(status_code=404, code="member_photo_not_found", message_en="Photo not available.")
    base_dir = _LOCAL_PHOTO_DIR.resolve()
    file_path = (base_dir / Path(row["photo_filename"]).name).resolve()
    if base_dir not in file_path.parents or not file_path.exists():
        raise DBESError(status_code=404, code="member_photo_not_found", message_en="Photo file missing.")
    return FileResponse(path=file_path, media_type=row["photo_mime_type"] or "image/jpeg")


@router.get("/lookup-enrollment")
def lookup_enrollment_reference(
    enrollment_number: str = Query(min_length=3, max_length=64),
    jurisdiction_id: uuid.UUID = Query(...),
    ctx: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    """Enrollment reference match check scoped strictly to one jurisdiction."""
    enforce_jurisdiction_permission(
        ctx, db, permission="scrutiny:review", jurisdiction_id=jurisdiction_id
    )
    adv = db.execute(
        select(Advocate).where(
            Advocate.bar_enrollment_number == enrollment_number.strip(),
            Advocate.primary_jurisdiction_id == jurisdiction_id,
        )
    ).scalar_one_or_none()
    if not adv:
        return {"matched": False, "enrollment_number": enrollment_number.strip(), "advocate": None}
    return {
        "matched": True,
        "enrollment_number": adv.bar_enrollment_number,
        "advocate": _serialize_advocate(db, adv, include_docs=False),
    }


@router.get("/{advocate_id}", response_model=AdvocateOut)
def get_advocate_detail(
    advocate_id: uuid.UUID,
    ctx: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    adv = db.execute(select(Advocate).where(Advocate.id == advocate_id)).scalar_one_or_none()
    if not adv:
        raise DBESError(status_code=404, code="advocate_not_found", message_en="Advocate record not found.")

    if adv.user_id != ctx.user.id:
        enforce_jurisdiction_permission(
            ctx,
            db,
            permission="advocates:read_restricted",
            jurisdiction_id=adv.primary_jurisdiction_id,
        )
    return _serialize_advocate(db, adv, include_docs=True)


@router.post("/documents/{document_id}/review", response_model=AdvocateDocumentOut)
def review_advocate_document(
    document_id: uuid.UUID,
    body: DocumentReviewRequest,
    ctx: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    doc = db.execute(select(AdvocateDocument).where(AdvocateDocument.id == document_id)).scalar_one_or_none()
    if not doc:
        raise DBESError(status_code=404, code="document_not_found", message_en="Document not found.")

    enforce_jurisdiction_permission(
        ctx, db, permission="scrutiny:review", jurisdiction_id=doc.jurisdiction_id
    )
    doc.review_status = body.review_status
    doc.reviewer_note = sanitize_text(body.reviewer_note)
    doc.reviewed_at = datetime.now(timezone.utc)
    doc.reviewed_by = ctx.user.id

    record_audit_event(
        db,
        actor_user_id=ctx.user.id,
        actor_role_snapshot=ctx.role_snapshot(),
        jurisdiction_id=doc.jurisdiction_id,
        action="advocate_document_reviewed",
        target_type="advocate_document",
        target_id=doc.id,
        payload={"review_status": body.review_status, "note": doc.reviewer_note},
        ip_address=ctx.ip_address,
        request_id=ctx.request_id,
    )
    db.commit()
    return AdvocateDocumentOut.model_validate(doc, from_attributes=True)
