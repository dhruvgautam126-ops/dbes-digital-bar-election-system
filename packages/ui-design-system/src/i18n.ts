import type { LanguageCode } from "./tokens";

export const COMMON_STRINGS: Record<LanguageCode, Record<string, string>> = {
  en: {
    brandTitle: "Digital Bar Election System (DBES)",
    brandSubtitle: "Ghaziabad Bar Association & Bar Council of Uttar Pradesh",
    demoBanner:
      "OFFICIAL LOCAL ROLL — Ghaziabad Bar Association 2026-27 (3,430 Verified Profiles). Live ballot casting disabled pending Bar Council authorization.",
    languageToggle: "हिन्दी",
    themeLight: "Light",
    themeDark: "Dark",
    signOut: "Sign Out",
    signIn: "Sign In",
    loading: "Loading institutional records...",
    noRecords: "No records found matching the current filter.",
    humanControlNotice:
      "Governance Policy: Automated checks raise advisory flags only. Final eligibility and scrutiny determinations require an authorized human officer with documented reason.",
    jurisdictionAll: "All Authorized Jurisdictions",
  },
  hi: {
    brandTitle: "डिजिटल बार निर्वाचन प्रणाली (DBES)",
    brandSubtitle: "गाज़ियाबाद बार एसोसिएशन एवं उत्तर प्रदेश बार काउंसिल",
    demoBanner:
      "स्थानीय आधिकारिक सूची — गाज़ियाबाद बार एसोसिएशन 2026-27 (3,430 सत्यापित प्रोफ़ाइल)। बार काउंसिल स्वीकृति तक लाइव मतदान अक्षम है।",
    languageToggle: "English",
    themeLight: "लाइट",
    themeDark: "डार्क",
    signOut: "लॉग आउट",
    signIn: "साइन इन",
    loading: "अभिलेख लोड हो रहे हैं...",
    noRecords: "वर्तमान फ़िल्टर से मेल खाने वाला कोई अभिलेख नहीं मिला।",
    humanControlNotice:
      "शासन नीति: स्वचालित जांच केवल परामर्शी संकेत देती है। अंतिम पात्रता और संवीक्षा निर्णय केवल अधिकृत मानवीय अधिकारी द्वारा कारण सहित लिया जाता है।",
    jurisdictionAll: "सभी अधिकृत क्षेत्राधिकार",
  },
};

export function tCommon(lang: LanguageCode, key: string): string {
  return COMMON_STRINGS[lang]?.[key] ?? COMMON_STRINGS.en[key] ?? key;
}
