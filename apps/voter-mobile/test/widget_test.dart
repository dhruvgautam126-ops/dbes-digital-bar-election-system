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

  testWidgets('DBES Voter renders demo banner, sign-in view, OTP tab, and EN/HI switcher', (WidgetTester tester) async {
    await tester.pumpWidget(const DbesVoterApp());
    expect(find.textContaining('DEMONSTRATION ONLY'), findsOneWidget);
    expect(find.text('Password Login'), findsOneWidget);
    expect(find.text('Phone / Gmail OTP'), findsOneWidget);

    await tester.tap(find.text('हिन्दी'));
    await tester.pumpAndSettle();
    expect(find.text(DbesStrings.get('hi', 'appTitle')), findsOneWidget);
  });
}
