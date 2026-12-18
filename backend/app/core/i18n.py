"""Bilingual (English / Hindi) label & message catalog for DBES backend responses."""

STATUS_LABELS = {
    "submitted": {"en": "Submitted", "hi": "प्रस्तुत (Submitted)"},
    "under_review": {"en": "Under Review", "hi": "समीक्षाधीन (Under Review)"},
    "verified": {"en": "Verified", "hi": "सत्यापित (Verified)"},
    "rejected": {"en": "Rejected", "hi": "अस्वीकृत (Rejected)"},
    "additional_info_required": {
        "en": "Additional Information Required",
        "hi": "अतिरिक्त जानकारी आवश्यक",
    },
    "appeal_pending": {"en": "Appeal Pending", "hi": "अपील लंबित (Appeal Pending)"},
}

DEMO_DISCLAIMER = {
    "en": (
        "DEMONSTRATION ONLY: Fictional advocate records and simulated administrative workflows. "
        "No live voting or legally binding election results."
    ),
    "hi": (
        "केवल प्रदर्शन हेतु: काल्पनिक अधिवक्ता अभिलेख और सिम्युलेटेड प्रशासनिक कार्यप्रवाह। "
        "कोई लाइव मतदान या विधिक रूप से बाध्यकारी परिणाम नहीं।"
    ),
}


def get_status_label(status_code: str) -> dict[str, str]:
    return STATUS_LABELS.get(
        status_code,
        {"en": status_code.replace("_", " ").title(), "hi": status_code},
    )
