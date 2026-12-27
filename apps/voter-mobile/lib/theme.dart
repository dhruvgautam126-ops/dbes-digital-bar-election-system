import 'package:flutter/material.dart';

class DbesTheme {
  static const Color navyPrimary = Color(0xFF0F2942);
  static const Color navySecondary = Color(0xFF1E3A5F);
  static const Color brassAccent = Color(0xFFB45309);
  static const Color lightBg = Color(0xFFF8FAFC);
  static const Color darkBg = Color(0xFF09111E);

  static ThemeData buildTheme({
    required bool darkMode,
    required bool highContrast,
  }) {
    final baseScheme = ColorScheme.fromSeed(
      seedColor: navyPrimary,
      brightness: darkMode ? Brightness.dark : Brightness.light,
      primary: highContrast && darkMode ? Colors.amberAccent : navyPrimary,
      secondary: brassAccent,
    );

    return ThemeData(
      useMaterial3: true,
      colorScheme: baseScheme,
      scaffoldBackgroundColor: darkMode
          ? (highContrast ? Colors.black : darkBg)
          : (highContrast ? Colors.white : lightBg),
      appBarTheme: const AppBarTheme(
        backgroundColor: navyPrimary,
        foregroundColor: Colors.white,
        elevation: 1,
      ),
      filledButtonTheme: FilledButtonThemeData(
        style: FilledButton.styleFrom(
          backgroundColor: highContrast && darkMode ? Colors.amberAccent : navyPrimary,
          foregroundColor: highContrast && darkMode ? Colors.black : Colors.white,
          disabledForegroundColor: Colors.white70,
        ),
      ),
      outlinedButtonTheme: OutlinedButtonThemeData(
        style: OutlinedButton.styleFrom(
          foregroundColor: darkMode ? const Color(0xFFE2E8F0) : navyPrimary,
          side: BorderSide(
            color: darkMode ? const Color(0xFF64748B) : const Color(0xFF94A3B8),
          ),
        ),
      ),
      cardTheme: CardThemeData(
        elevation: 0,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(12),
          side: BorderSide(
            color: highContrast
                ? (darkMode ? Colors.white : Colors.black)
                : (darkMode ? const Color(0xFF24344D) : const Color(0xFFCBD5E1)),
            width: highContrast ? 1.8 : 1.0,
          ),
        ),
      ),
    );
  }
}

class StatusMeta {
  final String labelEn;
  final String labelHi;
  final Color color;
  final IconData icon;

  const StatusMeta(this.labelEn, this.labelHi, this.color, this.icon);
}

const Map<String, StatusMeta> kStatusMeta = {
  'submitted': StatusMeta('Submitted', 'प्रस्तुत', Color(0xFF475569), Icons.upload_file),
  'under_review': StatusMeta('Under Review', 'समीक्षाधीन', Color(0xFF1D4ED8), Icons.pending_actions),
  'verified': StatusMeta('Verified', 'सत्यापित', Color(0xFF047857), Icons.verified),
  'rejected': StatusMeta('Rejected', 'अस्वीकृत', Color(0xFFB91C1C), Icons.cancel),
  'additional_info_required': StatusMeta(
    'Additional Information Required',
    'अतिरिक्त जानकारी आवश्यक',
    Color(0xFFB45309),
    Icons.info_outline,
  ),
  'appeal_pending': StatusMeta('Appeal Pending', 'अपील लंबित', Color(0xFF6D28D9), Icons.gavel),
};
