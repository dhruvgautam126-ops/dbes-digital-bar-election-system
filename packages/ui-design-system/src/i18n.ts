import type { LanguageCode } from "./tokens";

export const COMMON_STRINGS: Record<LanguageCode, Record<string, string>> = {
  en: {
    brandTitle: "Digital Bar Election System (DBES)",
    brandSubtitle: "Ghaziabad Bar Association & Bar Council of Uttar Pradesh",
    demoBanner:
      "DEMONSTRATION ENVIRONMENT ONLY — Fictional advocate records and simulated administrative workflows. No live voting or legally binding election results.",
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
      "केवल प्रदर्शन परिवेश — काल्पनिक अधिवक्ता अभिलेख और सिम्युलेटेड प्रशासनिक कार्यप्रवाह। कोई लाइव मतदान या विधिक रूप से बाध्यकारी परिणाम नहीं।",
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
