class DbesStrings {
  static const Map<String, Map<String, String>> _strings = {
    'en': {
      'appTitle': 'DBES Voter',
      'demoBanner':
          'OFFICIAL LOCAL ROLL — Ghaziabad Bar Association 2026-27 (3,430 Verified Profiles). Live ballot casting disabled pending Bar Council authorization.',
      'tabHome': 'Profile & Docs',
      'tabElections': 'Elections',
      'tabSimulator': '7-Seat Sim',
      'tabGrievance': 'Appeals',
      'tabSettings': 'Settings',
      'signInTitle': 'Password Login',
      'otpSignInTitle': 'Phone / Gmail OTP',
      'registerTitle': 'New Register',
      'sendDemoOtp': 'Send Simulated Demo OTP',
      'verifyDemoOtp': 'OK — Verify OTP & Open Profile',
      'myPapersTitle': 'My Important Papers (Fictional Demo Vault)',
      'viewPaper': 'View Paper',
      'verificationStatus': 'Verification Status',
      'eligibilityStatus': 'Eligibility Status',
      'uploadDemoDoc': 'Submit Fictional Demo Document',
      'submitComplaint': 'Submit Confidential Complaint',
      'submitAppeal': 'Submit Appeal (Preserves Prior Decision)',
      'accessibilityTitle': 'Accessibility Settings',
      'securityTitle': 'Account Security Settings',
      'languageLabel': 'Language / भाषा',
      'noVotingNotice':
          'Ballot casting is intentionally excluded from DBES demonstration scope.',
    },
    'hi': {
      'appTitle': 'डीबीईएस मतदाता',
      'demoBanner':
          'स्थानीय आधिकारिक सूची — गाज़ियाबाद बार एसोसिएशन 2026-27 (3,430 सत्यापित प्रोफ़ाइल)। बार काउंसिल स्वीकृति तक लाइव मतदान अक्षम है।',
      'tabHome': 'प्रोफ़ाइल',
      'tabElections': 'निर्वाचन',
      'tabSimulator': '7-सीट सिम',
      'tabGrievance': 'शिकायत/अपील',
      'tabSettings': 'सेटिंग्स',
      'signInTitle': 'पासवर्ड लॉगिन',
      'otpSignInTitle': 'फ़ोन / ईमेल ओटीपी',
      'registerTitle': 'नया पंजीकरण',
      'sendDemoOtp': 'डेमो ओटीपी भेजें (सिम्युलेटेड)',
      'verifyDemoOtp': 'OK — ओटीपी सत्यापित करें और प्रोफ़ाइल खोलें',
      'myPapersTitle': 'मेरे महत्वपूर्ण दस्तावेज़ (डेमो वॉल्ट)',
      'viewPaper': 'दस्तावेज़ देखें',
      'verificationStatus': 'सत्यापन स्थिति',
      'eligibilityStatus': 'पात्रता स्थिति',
      'uploadDemoDoc': 'काल्पनिक डेमो दस्तावेज़ अपलोड करें',
      'submitComplaint': 'गोपनीय शिकायत दर्ज करें',
      'submitAppeal': 'अपील दर्ज करें (पूर्व निर्णय सुरक्षित)',
      'accessibilityTitle': 'सुगम्यता (Accessibility) सेटिंग्स',
      'securityTitle': 'खाता सुरक्षा सेटिंग्स',
      'languageLabel': 'भाषा / Language',
      'noVotingNotice':
          'डीबीईएस प्रदर्शन दायरे में लाइव मतदान जानबूझकर शामिल नहीं है।',
    },
  };

  static String get(String lang, String key) {
    return _strings[lang]?[key] ?? _strings['en']?[key] ?? key;
  }
}
