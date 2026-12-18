"""Advisory discrepancy detection service.

CRITICAL GOVERNANCE RULE:
Automated checks flag potential missing info, duplicates, or rule thresholds ONLY.
They NEVER reject an advocate or determine final legal eligibility.
Final decisions always require an authorized human reviewer with written rationale.
"""

from datetime import datetime, timezone
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.advocates.models import Advocate, AdvocateDocument
from app.auth.models import User
from app.jurisdictions.models import ElectionRuleset


def compute_advisory_flags(
    db: Session,
    *,
    advocate: Advocate,
    ruleset: ElectionRuleset,
) -> list[dict]:
    """Compute non-binding advisory discrepancy alerts for human scrutiny review."""
    flags: list[dict] = []
    docs = db.execute(
        select(AdvocateDocument).where(AdvocateDocument.advocate_id == advocate.id)
    ).scalars().all()
    doc_types = {d.document_type for d in docs}

    if "enrollment_certificate" not in doc_types:
        flags.append(
            {
                "code": "MISSING_ENROLLMENT_CERT",
                "severity": "warning",
                "advisory_only": True,
                "message_en": "Missing demo enrollment certificate upload.",
                "message_hi": "डेमो नामांकन प्रमाणपत्र अपलोड अनुपलब्ध है।",
            }
        )

    if ruleset.requires_cop and ("cop_certificate" not in doc_types or not advocate.cop_valid_demo):
        flags.append(
            {
                "code": "COP_VERIFICATION_ALERT",
                "severity": "warning",
                "advisory_only": True,
                "message_en": "Certificate of Practice (CoP) upload or validity flag requires human check.",
                "message_hi": "प्रैक्टिस प्रमाणपत्र (CoP) अपलोड या वैधता की मानवीय जांच आवश्यक है।",
            }
        )

    if ruleset.requires_bar_dues_clearance and not advocate.bar_dues_cleared_demo:
        flags.append(
            {
                "code": "BAR_DUES_ALERT",
                "severity": "warning",
                "advisory_only": True,
                "message_en": "Local bar dues clearance is marked pending in demo record.",
                "message_hi": "डेमो रिकॉर्ड में स्थानीय बार शुल्क समाशोधन लंबित है।",
            }
        )

    practice_years = datetime.now(timezone.utc).year - advocate.enrollment_year
    if practice_years < ruleset.min_practice_years_voter:
        flags.append(
            {
                "code": "MIN_PRACTICE_YEARS_VOTER",
                "severity": "info",
                "advisory_only": True,
                "message_en": (
                    f"Calculated practice tenure ({practice_years} yrs) is below ruleset threshold "
                    f"({ruleset.min_practice_years_voter} yrs). Verify manually."
                ),
                "message_hi": "गणना की गई प्रैक्टिस अवधि नियम सीमा से कम है; कृपया मैन्युअल सत्यापन करें।",
            }
        )

    if advocate.cop_number:
        dup_cop_count = db.execute(
            select(func.count(Advocate.id)).where(
                Advocate.cop_number == advocate.cop_number,
                Advocate.id != advocate.id,
            )
        ).scalar_one()
        if dup_cop_count > 0:
            flags.append(
                {
                    "code": "DUPLICATE_COP_REFERENCE",
                    "severity": "high",
                    "advisory_only": True,
                    "message_en": f"Possible duplicate CoP reference shared with {dup_cop_count} other record(s).",
                    "message_hi": "अन्य अभिलेख के साथ संभावित डुप्लिकेट CoP संदर्भ पाया गया।",
                }
            )

    adv_user = db.execute(select(User).where(User.id == advocate.user_id)).scalar_one()
    same_name_count = db.execute(
        select(func.count(Advocate.id))
        .join(User, User.id == Advocate.user_id)
        .where(
            func.lower(User.full_name) == adv_user.full_name.lower(),
            Advocate.primary_jurisdiction_id == advocate.primary_jurisdiction_id,
            Advocate.id != advocate.id,
        )
    ).scalar_one()
    if same_name_count > 0:
        flags.append(
            {
                "code": "POSSIBLE_DUPLICATE_NAME",
                "severity": "warning",
                "advisory_only": True,
                "message_en": "Another advocate in this jurisdiction has an identical display name.",
                "message_hi": "इस क्षेत्राधिकार में समान नाम का एक अन्य अधिवक्ता मौजूद है।",
            }
        )

    return flags
