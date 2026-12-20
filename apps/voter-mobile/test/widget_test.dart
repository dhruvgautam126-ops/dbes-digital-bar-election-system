import 'dart:ui';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:dbes_voter/api_service.dart';
import 'package:dbes_voter/main.dart';
import 'package:dbes_voter/theme.dart';
import 'package:dbes_voter/l10n.dart';

class _FakeSimVoterApi extends DbesVoterApi {
  int interactiveClicks = 0;

  _FakeSimVoterApi() : super(baseUrl: 'http://127.0.0.1:8000/api/v1');

  @override
  Future<Map<String, dynamic>> login(String email, String password) async {
    accessToken = 'fake-jwt';
    return {'access_token': 'fake-jwt'};
  }

  @override
  Future<Map<String, dynamic>> getMyAdvocateProfile() async => {
        'id': 'adv-1',
        'full_name': 'Adv. Sim Test (Demo)',
        'full_name_hi': 'अधिवक्ता सिम टेस्ट',
        'email': 'sim@test.demo',
        'jurisdiction_code': 'GBA',
        'primary_jurisdiction_id': 'jur-gba',
        'bar_enrollment_number': 'UP/DEMO/GBA/1001',
        'cop_number': 'COP/DEMO/1001',
        'verification_status': 'verified',
        'eligibility_status': 'verified',
        'documents': [],
      };

  @override
  Future<List<dynamic>> getMyComplaints() async => [];

  @override
  Future<List<dynamic>> getMyAppeals() async => [];

  @override
  Future<List<dynamic>> getNotifications() async => [];

  @override
  Future<List<dynamic>> getPublicElections() async => [];

  @override
  Future<List<dynamic>> getPublicCandidates() async => [];

  @override
  Future<List<dynamic>> getPublicNotices() async => [];

  @override
  Future<List<dynamic>> getMyNominations() async => [];

  @override
  Future<Map<String, dynamic>> getSevenSeatSimulation() async => {
        'title_en': '7-Seat Simulation (28,000 Voters Demo)',
        'title_hi': '7-सीट सिमुलेशन',
        'disclaimer_en': 'Fictional non-binding simulation only.',
        'disclaimer_hi': 'केवल काल्पनिक सिमुलेशन।',
        'seats_count': 7,
        'candidates_per_seat': 4,
        'voters_per_seat': 4000,
        'total_target_voters': 28000,
        'total_simulated_cast': 28000 + interactiveClicks,
        'benchmark_summary': {
          'phase2_multi_worker_28k': {'voter_throughput_vps': 750.1, 'p95_ms': 3617.04},
        },
        'seats': [
          for (int s = 1; s <= 7; s++)
            {
              'seat_no': s,
              'post_code': 'SEAT-$s',
              'post_title_en': 'Seat $s — Demo Post',
              'post_title_hi': 'सीट $s',
              'voters_target': 4000,
              'simulated_cast': 4000,
              'leader_name': 'Candidate $s.1',
              'candidates': [
                for (int c = 1; c <= 4; c++)
                  {
                    'candidate_id': 'cand-$s-$c',
                    'name': 'Candidate $s.$c',
                    'name_hi': 'प्रत्याशी $s.$c',
                    'ballot_serial_demo': c,
                    'simulated_count': c == 1 ? 1400 : (c == 2 ? 1100 : (c == 3 ? 900 : 600)),
                    'share_percent': c == 1 ? 35.0 : 21.7,
                  },
              ],
            },
        ],
      };

  @override
  Future<Map<String, dynamic>> runInteractiveSimulation(Map<String, dynamic> body) async {
    interactiveClicks += 1;
    return {
      'message_en': 'Recorded interactive demo selection.',
      'simulation': await getSevenSeatSimulation(),
    };
  }
}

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

  testWidgets('Authenticated DBES Voter navigates to 7-Seat Sim tab and runs interactive pick without overflow',
      (WidgetTester tester) async {
    tester.view.physicalSize = const Size(390, 844);
    tester.view.devicePixelRatio = 1.0;
    addTearDown(tester.view.resetPhysicalSize);

    final fakeApi = _FakeSimVoterApi();
    await tester.pumpWidget(DbesVoterApp(apiOverride: fakeApi));

    await tester.enterText(find.widgetWithText(TextField, 'Advocate Email (Demo)'), 'sim@test.demo');
    await tester.enterText(find.widgetWithText(TextField, 'Password'), 'demo123');
    await tester.tap(find.text('Sign In to DBES Voter'));
    await tester.pumpAndSettle();

    await tester.tap(find.text(DbesStrings.get('en', 'tabSimulator')));
    await tester.pumpAndSettle();

    expect(find.textContaining('7-Seat Simulation'), findsOneWidget);
    expect(find.text('Seat 1 — Demo Post'), findsOneWidget);
    await tester.ensureVisible(find.text('#1 Candidate 1.1'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('#1 Candidate 1.1'));
    await tester.pumpAndSettle();
    await tester.drag(find.byType(ListView).first, const Offset(0, 450));
    await tester.pumpAndSettle();
    await tester.tap(find.textContaining('Simulate My Pick (1/7)'));
    await tester.pumpAndSettle();
    expect(fakeApi.interactiveClicks, 1);
  });
}
