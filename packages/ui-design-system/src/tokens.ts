export const DBES_COLORS = {
  navyPrimary: "#0F2942",
  navySecondary: "#1E3A5F",
  brassAccent: "#B45309",
  emeraldVerified: "#047857",
  crimsonAlert: "#B91C1C",
  indigoReview: "#1D4ED8",
  violetAppeal: "#6D28D9",
  slateLightBg: "#F8FAFC",
  slateDarkBg: "#09111E",
} as const;

export type LanguageCode = "en" | "hi";
export type PortalKind = "public" | "scrutiny" | "admin" | "voter";

export interface StatusStyle {
  labelEn: string;
  labelHi: string;
  badgeClass: string;
  symbol: string;
}

export const STATUS_REGISTRY: Record<string, StatusStyle> = {
  submitted: {
    labelEn: "Submitted",
    labelHi: "प्रस्तुत",
    badgeClass: "bg-slate-100 text-slate-800 border-slate-300 dark:bg-slate-800 dark:text-slate-100 dark:border-slate-600",
    symbol: "●",
  },
  under_review: {
    labelEn: "Under Review",
    labelHi: "समीक्षाधीन",
    badgeClass: "bg-blue-50 text-blue-800 border-blue-300 dark:bg-blue-950 dark:text-blue-200 dark:border-blue-700",
    symbol: "◔",
  },
  verified: {
    labelEn: "Verified",
    labelHi: "सत्यापित",
    badgeClass: "bg-emerald-50 text-emerald-800 border-emerald-300 dark:bg-emerald-950 dark:text-emerald-200 dark:border-emerald-700",
    symbol: "✓",
  },
  accepted: {
    labelEn: "Accepted",
    labelHi: "स्वीकृत",
    badgeClass: "bg-emerald-50 text-emerald-800 border-emerald-300 dark:bg-emerald-950 dark:text-emerald-200 dark:border-emerald-700",
    symbol: "✓",
  },
  approved: {
    labelEn: "Approved",
    labelHi: "अनुमोदित",
    badgeClass: "bg-emerald-50 text-emerald-800 border-emerald-300 dark:bg-emerald-950 dark:text-emerald-200 dark:border-emerald-700",
    symbol: "✓",
  },
  published: {
    labelEn: "Published",
    labelHi: "प्रकाशित",
    badgeClass: "bg-emerald-50 text-emerald-800 border-emerald-300 dark:bg-emerald-950 dark:text-emerald-200 dark:border-emerald-700",
    symbol: "★",
  },
  rejected: {
    labelEn: "Rejected",
    labelHi: "अस्वीकृत",
    badgeClass: "bg-red-50 text-red-800 border-red-300 dark:bg-red-950 dark:text-red-200 dark:border-red-700",
    symbol: "✕",
  },
  additional_info_required: {
    labelEn: "Additional Information Required",
    labelHi: "अतिरिक्त जानकारी आवश्यक",
    badgeClass: "bg-amber-50 text-amber-900 border-amber-400 dark:bg-amber-950 dark:text-amber-200 dark:border-amber-700",
    symbol: "!",
  },
  appeal_pending: {
    labelEn: "Appeal Pending",
    labelHi: "अपील लंबित",
    badgeClass: "bg-violet-50 text-violet-800 border-violet-300 dark:bg-violet-950 dark:text-violet-200 dark:border-violet-700",
    symbol: "⚖",
  },
  allowed: {
    labelEn: "Appeal Allowed",
    labelHi: "अपील स्वीकृत",
    badgeClass: "bg-emerald-50 text-emerald-800 border-emerald-300 dark:bg-emerald-950 dark:text-emerald-200 dark:border-emerald-700",
    symbol: "✓",
  },
  dismissed: {
    labelEn: "Dismissed",
    labelHi: "खारिज",
    badgeClass: "bg-red-50 text-red-800 border-red-300 dark:bg-red-950 dark:text-red-200 dark:border-red-700",
    symbol: "✕",
  },
  certified_demo: {
    labelEn: "Certified (Demo)",
    labelHi: "प्रमाणित (डेमो)",
    badgeClass: "bg-emerald-50 text-emerald-900 border-emerald-400 dark:bg-emerald-950 dark:text-emerald-200 dark:border-emerald-700",
    symbol: "★",
  },
  reconciliation_verified: {
    labelEn: "Reconciliation Verified",
    labelHi: "मिलान सत्यापित",
    badgeClass: "bg-blue-50 text-blue-900 border-blue-300 dark:bg-blue-950 dark:text-blue-200 dark:border-blue-700",
    symbol: "✓",
  },
  pending: {
    labelEn: "Pending",
    labelHi: "लंबित",
    badgeClass: "bg-amber-50 text-amber-900 border-amber-300 dark:bg-amber-950 dark:text-amber-200 dark:border-amber-700",
    symbol: "◔",
  },
};
