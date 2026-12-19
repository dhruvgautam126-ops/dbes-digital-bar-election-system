import 'dart:ui';
import 'package:flutter_test/flutter_test.dart';
import 'package:dbes_voter/main.dart';
import 'package:dbes_voter/theme.dart';
import 'package:dbes_voter/l10n.dart';

void main() {
  test('All six required advocate status labels exist in EN and HI', () {
    for (final key in const [
      'submitted',
      'under_review',
      'verified',
      'rejected',
      'additional_info_required',
      'appeal_pending',
    ]) {
      expect(kStatusMeta.containsKey(key), isTrue);
      expect(kStatusMeta[key]!.labelEn.isNotEmpty, isTrue);
      expect(kStatusMeta[key]!.labelHi.isNotEmpty, isTrue);
    }
  });

  testWidgets('DBES Voter renders cleanly on 360px mobile screen without overflow across auth tabs & EN/HI',
      (WidgetTester tester) async {
    tester.view.physicalSize = const Size(360, 800);
    tester.view.devicePixelRatio = 1.0;
    addTearDown(tester.view.resetPhysicalSize);

    await tester.pumpWidget(const DbesVoterApp());
    expect(find.textContaining('DEMONSTRATION ONLY'), findsOneWidget);
    expect(find.text('Password Login'), findsOneWidget);
    expect(find.text('Phone / Gmail OTP'), findsOneWidget);
    expect(find.text('Laptop Backend Server URL (Wi-Fi LAN / Local)'), findsOneWidget);
    expect(find.text('Connect & Sync Server'), findsOneWidget);

    await tester.tap(find.text('Phone / Gmail OTP'));
    await tester.pumpAndSettle();
    expect(find.text('Send Simulated Demo OTP'), findsOneWidget);

    await tester.tap(find.text('New Register'));
    await tester.pumpAndSettle();
    expect(find.text('Submit Demo Registration'), findsOneWidget);

    await tester.tap(find.text('हिन्दी'));
    await tester.pumpAndSettle();
    expect(find.text(DbesStrings.get('hi', 'appTitle')), findsOneWidget);
  });

  testWidgets('DBES Voter renders cleanly on 1280x800 Desktop layout', (WidgetTester tester) async {
    tester.view.physicalSize = const Size(1280, 800);
    tester.view.devicePixelRatio = 1.0;
    addTearDown(tester.view.resetPhysicalSize);

    await tester.pumpWidget(const DbesVoterApp());
    expect(find.text('Password Login'), findsOneWidget);
    expect(find.text('Connect & Sync Server'), findsOneWidget);
  });
}
