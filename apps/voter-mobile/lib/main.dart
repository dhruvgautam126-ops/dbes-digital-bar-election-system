import 'dart:async';
import 'dart:convert';
import 'package:flutter/material.dart';
import 'api_service.dart';
import 'l10n.dart';
import 'theme.dart';

void main() {
  runApp(const DbesVoterApp());
}

class DbesVoterApp extends StatefulWidget {
  final DbesVoterApi? apiOverride;
  const DbesVoterApp({super.key, this.apiOverride});

  @override
  State<DbesVoterApp> createState() => _DbesVoterAppState();
}

enum _AuthMode { password, otp, register }

class _DbesVoterAppState extends State<DbesVoterApp> {
  late final DbesVoterApi _api = widget.apiOverride ?? DbesVoterApi();
  String _lang = 'en';
  bool _darkMode = false;
  bool _highContrast = false;
  double _fontScale = 1.0;

  bool _isAuthenticated = false;
  int _tabIndex = 0;
  _AuthMode _authMode = _AuthMode.password;
  bool _loading = false;
  String? _statusMessage;
  String? _simulatedOtpPreview;

  Map<String, dynamic>? _advocate;
  List<dynamic> _elections = [];
  List<dynamic> _candidates = [];
  List<dynamic> _notices = [];
  List<dynamic> _complaints = [];
  List<dynamic> _appeals = [];
  List<dynamic> _notifications = [];
  List<dynamic> _nominations = [];
  String? _mfaSecretPreview;

  // Server connection (LAN IP for Android APK or localhost for web)
  final _serverUrlCtrl = TextEditingController();

  // Nomination demo controllers
  String? _nomElectionId;
  final _nomPostCodeCtrl = TextEditingController(text: 'MEMBER_EXEC');
  final _nomPostTitleEnCtrl = TextEditingController(text: 'Executive Member (Demo)');
  final _nomProposerCtrl = TextEditingController();
  final _nomSeconderCtrl = TextEditingController();
  final _nomManifestoCtrl = TextEditingController();
  Timer? _liveSyncTimer;

  // Login, OTP & registration controllers
  final _loginEmailCtrl = TextEditingController();
  final _loginPassCtrl = TextEditingController();
  final _otpEmailCtrl = TextEditingController();
  final _otpCopCtrl = TextEditingController();
  final _otpPhoneCtrl = TextEditingController();
  final _otpCodeCtrl = TextEditingController();
  final _regNameCtrl = TextEditingController();
  final _regEmailCtrl = TextEditingController();
  final _regPhoneCtrl = TextEditingController();
  final _regPassCtrl = TextEditingController();
  final _regEnrollCtrl = TextEditingController();
  final _regCityCtrl = TextEditingController(text: 'Ghaziabad');
  String _regJur = 'GBA';

  // Edit profile controllers
  final _editNameCtrl = TextEditingController();
  final _editEmailCtrl = TextEditingController();
  final _editPhoneCtrl = TextEditingController();
  final _editCityCtrl = TextEditingController();
  final _editChamberCtrl = TextEditingController();
  final _editCopCtrl = TextEditingController();

  // Document & grievance controllers
  String _docType = 'enrollment_certificate';
  String _compCategory = 'roll_error';
  final _compTitleCtrl = TextEditingController();
  final _compDescCtrl = TextEditingController();
  final _appealGroundsCtrl = TextEditingController();
  final _currPwCtrl = TextEditingController();
  final _newPwCtrl = TextEditingController();

  @override
  void initState() {
    super.initState();
    _serverUrlCtrl.text = _api.baseUrl;
    _loadPublicData();
    _liveSyncTimer = Timer.periodic(const Duration(seconds: 12), (_) {
      if (mounted && !_loading && _isAuthenticated) {
        _refreshAuthenticatedSilently();
      }
    });
  }

  @override
  void dispose() {
    _liveSyncTimer?.cancel();
    super.dispose();
  }

  Future<void> _refreshAuthenticatedSilently() async {
    try {
      final results = await Future.wait([
        _api.getMyAdvocateProfile(),
        _api.getMyComplaints(),
        _api.getMyAppeals(),
        _api.getNotifications(),
        _api.getPublicElections(),
        _api.getPublicCandidates(),
        _api.getPublicNotices(),
        _api.getMyNominations().catchError((_) => <dynamic>[]),
      ]);
      if (!mounted) return;
      setState(() {
        _advocate = results[0] as Map<String, dynamic>;
        _complaints = results[1] as List<dynamic>;
        _appeals = results[2] as List<dynamic>;
        _notifications = results[3] as List<dynamic>;
        _elections = results[4] as List<dynamic>;
        _candidates = results[5] as List<dynamic>;
        _notices = results[6] as List<dynamic>;
        _nominations = results[7] as List<dynamic>;
      });
    } catch (_) {}
  }

  Future<void> _loadPublicData() async {
    try {
      final results = await Future.wait([
        _api.getPublicElections(),
        _api.getPublicCandidates(),
        _api.getPublicNotices(),
      ]);
      if (!mounted) return;
      setState(() {
        _elections = results[0];
        _candidates = results[1];
        _notices = results[2];
      });
    } catch (_) {}
  }

  Future<void> _loadAuthenticatedData() async {
    setState(() => _loading = true);
    try {
      final results = await Future.wait([
        _api.getMyAdvocateProfile(),
        _api.getMyComplaints(),
        _api.getMyAppeals(),
        _api.getNotifications(),
        _api.getPublicElections(),
        _api.getPublicCandidates(),
        _api.getPublicNotices(),
        _api.getMyNominations().catchError((_) => <dynamic>[]),
      ]);
      if (!mounted) return;
      final adv = results[0] as Map<String, dynamic>;
      _editNameCtrl.text = adv['full_name']?.toString() ?? '';
      _editEmailCtrl.text = adv['email']?.toString() ?? '';
      _editPhoneCtrl.text = adv['phone_number']?.toString() ?? '';
      _editCityCtrl.text = adv['practice_city']?.toString() ?? '';
      _editChamberCtrl.text = adv['chamber_address_demo']?.toString() ?? '';
      _editCopCtrl.text = adv['cop_number']?.toString() ?? '';
      setState(() {
        _advocate = adv;
        _complaints = results[1] as List<dynamic>;
        _appeals = results[2] as List<dynamic>;
        _notifications = results[3] as List<dynamic>;
        _elections = results[4] as List<dynamic>;
        _candidates = results[5] as List<dynamic>;
        _notices = results[6] as List<dynamic>;
        _nominations = results[7] as List<dynamic>;
        if (_nomElectionId == null && _elections.isNotEmpty) {
          _nomElectionId = _elections.first['id']?.toString();
        }
        _highContrast = adv['accessibility_high_contrast'] == true;
        _fontScale = (adv['accessibility_font_scale'] as num?)?.toDouble() ?? 1.0;
      });
    } catch (e) {
      if (mounted) setState(() => _statusMessage = e.toString());
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  Future<void> _handleSignIn() async {
    setState(() {
      _loading = true;
      _statusMessage = null;
    });
    try {
      await _api.login(_loginEmailCtrl.text, _loginPassCtrl.text);
      setState(() => _isAuthenticated = true);
      await _loadAuthenticatedData();
    } catch (e) {
      setState(() => _statusMessage = e.toString());
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  Future<void> _runAsyncAction(Future<void> Function() action) async {
    setState(() {
      _loading = true;
      _statusMessage = null;
    });
    try {
      await action();
    } catch (e) {
      if (mounted) setState(() => _statusMessage = e.toString());
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  Future<void> _handleRequestOtp({bool fromProfile = false}) async {
    final phone = (fromProfile ? _editPhoneCtrl.text : _otpPhoneCtrl.text).trim();
    if (phone.length < 8) {
      setState(() => _statusMessage = 'Enter a valid demo mobile number (min 8 digits, e.g. +91-90000-11001).');
      return;
    }
    await _runAsyncAction(() async {
      final res = await _api.requestDemoOtp(
        email: fromProfile ? _editEmailCtrl.text : _otpEmailCtrl.text,
        copNumber: fromProfile ? _editCopCtrl.text : _otpCopCtrl.text,
        phoneNumber: phone,
      );
      setState(() {
        _simulatedOtpPreview = res['demo_otp_preview']?.toString();
        _statusMessage =
            'Simulated Local Demo OTP generated (no real SMS sent): $_simulatedOtpPreview';
      });
    });
  }

  Future<void> _handleVerifyOtp({bool fromProfile = false}) async {
    final phone = (fromProfile ? _editPhoneCtrl.text : _otpPhoneCtrl.text).trim();
    if (phone.length < 8) {
      setState(() => _statusMessage = 'Enter the mobile number used to request the Demo OTP.');
      return;
    }
    await _runAsyncAction(() async {
      await _api.verifyDemoOtp(
        email: fromProfile ? _editEmailCtrl.text : _otpEmailCtrl.text,
        copNumber: fromProfile ? _editCopCtrl.text : _otpCopCtrl.text,
        phoneNumber: phone,
        otpCode: _otpCodeCtrl.text,
      );
      if (!fromProfile && _editPhoneCtrl.text.trim().isEmpty) {
        _editPhoneCtrl.text = phone;
      }
      _otpCodeCtrl.clear();
      setState(() {
        _isAuthenticated = true;
        _simulatedOtpPreview = null;
        _statusMessage = 'OTP verified — profile and demo paper vault unlocked.';
      });
      await _loadAuthenticatedData();
    });
  }

  Future<void> _handleViewPaper(Map<String, dynamic> doc) async {
    try {
      final preview = await _api.fetchDocumentContentPreview(doc['id'].toString());
      if (!mounted) return;
      showDialog<void>(
        context: context,
        builder: (ctx) => AlertDialog(
          title: Text('${doc['document_type']} (${doc['original_filename']})'),
          content: SingleChildScrollView(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              mainAxisSize: MainAxisSize.min,
              children: [
                Text('Status: ${doc['review_status']} | Fictional Demo Only',
                    style: const TextStyle(fontSize: 12, fontWeight: FontWeight.bold)),
                const SizedBox(height: 6),
                Text('SHA-256: ${doc['sha256_checksum']}',
                    style: const TextStyle(fontFamily: 'monospace', fontSize: 10)),
                const Divider(height: 16),
                SelectableText(preview, style: const TextStyle(fontFamily: 'monospace', fontSize: 12)),
              ],
            ),
          ),
          actions: [
            TextButton(onPressed: () => Navigator.of(ctx).pop(), child: const Text('Close')),
          ],
        ),
      );
    } catch (e) {
      setState(() => _statusMessage = e.toString());
    }
  }

  Future<void> _handleRegister() async {
    setState(() {
      _loading = true;
      _statusMessage = null;
    });
    try {
      await _api.registerAdvocate({
        'email': _regEmailCtrl.text.trim(),
        if (_regPhoneCtrl.text.trim().isNotEmpty) 'phone_number': _regPhoneCtrl.text.trim(),
        'password': _regPassCtrl.text,
        'full_name': _regNameCtrl.text.trim(),
        'jurisdiction_code': _regJur,
        'bar_enrollment_number': _regEnrollCtrl.text.trim(),
        'enrollment_year': 2021,
        'practice_city': _regCityCtrl.text.trim(),
        'preferred_language': _lang,
        'acknowledge_fictional_demo': true,
      });
      setState(() {
        _isAuthenticated = true;
        _statusMessage = 'Demo registration submitted for human review.';
      });
      await _loadAuthenticatedData();
    } catch (e) {
      setState(() => _statusMessage = e.toString());
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  Future<void> _handleUploadDemoDoc() async {
    if (_advocate == null) return;
    setState(() => _loading = true);
    try {
      final sampleText =
          'FICTIONAL DEMO DOCUMENT ONLY\nType: $_docType\nAdvocate: ${_advocate!['full_name']}\nEnrollment: ${_advocate!['bar_enrollment_number']}\n';
      await _api.uploadDemoDocument(
        docType: _docType,
        filename: 'fictional_${_docType}_demo.txt',
        bytes: utf8.encode(sampleText),
      );
      setState(() => _statusMessage = 'Fictional demo file uploaded with SHA-256 verification.');
      await _loadAuthenticatedData();
    } catch (e) {
      setState(() => _statusMessage = e.toString());
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  Future<void> _handleSaveAndTestServerUrl() async {
    final url = _serverUrlCtrl.text.trim().replaceAll(RegExp(r'/*$'), '');
    if (url.isEmpty) return;
    setState(() {
      _loading = true;
      _statusMessage = null;
    });
    try {
      _api.baseUrl = url;
      final health = await _api.checkServerHealth();
      await _loadPublicData();
      setState(() {
        _statusMessage = 'Connected to DBES server (${health['status'] ?? 'ok'}) at $url';
      });
    } catch (e) {
      setState(() => _statusMessage = 'Connection failed ($url): $e');
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  Future<void> _handleSubmitNomination() async {
    if (_nomElectionId == null && _elections.isNotEmpty) {
      _nomElectionId = _elections.first['id']?.toString();
    }
    if (_nomElectionId == null) {
      setState(() => _statusMessage = 'No demonstration election available for nomination.');
      return;
    }
    setState(() {
      _loading = true;
      _statusMessage = null;
    });
    try {
      final manifestoEn = _nomManifestoCtrl.text.trim().length >= 10
          ? _nomManifestoCtrl.text.trim()
          : 'Fictional demonstration manifesto statement for scrutiny review.';
      await _api.submitNomination({
        'election_id': _nomElectionId,
        'post_code': _nomPostCodeCtrl.text.trim(),
        'post_title_en': _nomPostTitleEnCtrl.text.trim(),
        'post_title_hi': '${_nomPostTitleEnCtrl.text.trim()} (डेमो)',
        'proposer_advocate_ref': _nomProposerCtrl.text.trim(),
        'seconder_advocate_ref': _nomSeconderCtrl.text.trim(),
        'manifesto_summary_en': manifestoEn,
        'manifesto_summary_hi': manifestoEn,
      });
      _nomManifestoCtrl.clear();
      setState(() => _statusMessage = 'Demo nomination submitted for human scrutiny review.');
      await _loadAuthenticatedData();
    } catch (e) {
      setState(() => _statusMessage = e.toString());
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  Widget _buildStatusPill(String rawStatus) {
    final meta = kStatusMeta[rawStatus] ??
        const StatusMeta('Submitted', 'प्रस्तुत', Color(0xFF475569), Icons.info);
    final label = _lang == 'hi' ? meta.labelHi : meta.labelEn;
    return Semantics(
      label: 'Status: $label',
      child: Container(
        padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 5),
        decoration: BoxDecoration(
          color: meta.color.withValues(alpha: 0.14),
          borderRadius: BorderRadius.circular(20),
          border: Border.all(color: meta.color),
        ),
        child: Row(
          mainAxisSize: MainAxisSize.min,
          children: [
            Icon(meta.icon, size: 14, color: meta.color),
            const SizedBox(width: 5),
            Text(
              label,
              style: TextStyle(fontSize: 12, fontWeight: FontWeight.w700, color: meta.color),
            ),
          ],
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      debugShowCheckedModeBanner: false,
      title: 'DBES Voter (Demo)',
      theme: DbesTheme.buildTheme(darkMode: _darkMode, highContrast: _highContrast),
      builder: (context, child) {
        return MediaQuery.withClampedTextScaling(
          minScaleFactor: _fontScale,
          maxScaleFactor: _fontScale,
          child: child ?? const SizedBox.shrink(),
        );
      },
      home: Builder(
        builder: (innerCtx) {
          final screenWidth = MediaQuery.sizeOf(innerCtx).width;
          final isWideScreen = screenWidth >= 760;
          final navSpecs = [
            (icon: Icons.badge_outlined, label: DbesStrings.get(_lang, 'tabHome')),
            (icon: Icons.event_note, label: DbesStrings.get(_lang, 'tabElections')),
            (icon: Icons.gavel_outlined, label: DbesStrings.get(_lang, 'tabGrievance')),
            (icon: Icons.settings_accessibility, label: DbesStrings.get(_lang, 'tabSettings')),
          ];
          final activeView = _isAuthenticated
              ? (isWideScreen
                  ? Row(
                      children: [
                        NavigationRail(
                          extended: screenWidth >= 1080,
                          selectedIndex: _tabIndex,
                          onDestinationSelected: (idx) => setState(() => _tabIndex = idx),
                          destinations: navSpecs
                              .map((n) => NavigationRailDestination(icon: Icon(n.icon), label: Text(n.label)))
                              .toList(),
                        ),
                        const VerticalDivider(thickness: 1, width: 1),
                        Expanded(
                          child: Center(
                            child: ConstrainedBox(
                              constraints: const BoxConstraints(maxWidth: 920),
                              child: _buildAuthenticatedBody(),
                            ),
                          ),
                        ),
                      ],
                    )
                  : _buildAuthenticatedBody())
              : _buildAuthBody();

          return Scaffold(
            appBar: AppBar(
              title: Row(
                children: [
                  const Icon(Icons.balance, color: Color(0xFFFBBF24)),
                  const SizedBox(width: 8),
                  Flexible(
                    child: Text(
                      DbesStrings.get(_lang, 'appTitle'),
                      overflow: TextOverflow.ellipsis,
                    ),
                  ),
                ],
              ),
              actions: [
                IconButton(
                  tooltip: 'Refresh Data',
                  icon: const Icon(Icons.refresh),
                  onPressed: _loading
                      ? null
                      : () => _isAuthenticated ? _loadAuthenticatedData() : _loadPublicData(),
                ),
                TextButton(
                  onPressed: () => setState(() => _lang = _lang == 'en' ? 'hi' : 'en'),
                  child: Text(
                    _lang == 'en' ? 'हिन्दी' : 'English',
                    style: const TextStyle(color: Colors.white, fontWeight: FontWeight.bold),
                  ),
                ),
                IconButton(
                  tooltip: 'Toggle Dark Mode',
                  icon: Icon(_darkMode ? Icons.light_mode : Icons.dark_mode),
                  onPressed: () => setState(() => _darkMode = !_darkMode),
                ),
              ],
            ),
            body: Column(
              children: [
                Container(
                  width: double.infinity,
                  color: const Color(0xFFFEF3C7),
                  padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
                  child: Text(
                    DbesStrings.get(_lang, 'demoBanner'),
                    textAlign: TextAlign.center,
                    style: const TextStyle(
                      fontSize: 11,
                      fontWeight: FontWeight.w700,
                      color: Color(0xFF78350F),
                    ),
                  ),
                ),
                if (_statusMessage != null)
                  MaterialBanner(
                    content: Text(_statusMessage!, style: const TextStyle(fontSize: 12)),
                    actions: [
                      TextButton(
                        onPressed: () => setState(() => _statusMessage = null),
                        child: const Text('Dismiss'),
                      ),
                    ],
                  ),
                if (_loading) const LinearProgressIndicator(),
                Expanded(child: activeView),
              ],
            ),
            bottomNavigationBar: _isAuthenticated && !isWideScreen
                ? NavigationBar(
                    selectedIndex: _tabIndex,
                    onDestinationSelected: (idx) => setState(() => _tabIndex = idx),
                    destinations: navSpecs
                        .map((n) => NavigationDestination(icon: Icon(n.icon), label: n.label))
                        .toList(),
                  )
                : null,
          );
        },
      ),
    );
  }

  Widget _buildAuthBody() {
    return SingleChildScrollView(
      padding: const EdgeInsets.all(16),
      child: Center(
        child: ConstrainedBox(
          constraints: const BoxConstraints(maxWidth: 480),
          child: Card(
            child: Padding(
              padding: const EdgeInsets.all(20),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  SegmentedButton<_AuthMode>(
                    showSelectedIcon: false,
                    segments: [
                      ButtonSegment(
                        value: _AuthMode.password,
                        label: Text(
                          DbesStrings.get(_lang, 'signInTitle'),
                          maxLines: 1,
                          overflow: TextOverflow.ellipsis,
                          style: const TextStyle(fontSize: 12),
                        ),
                      ),
                      ButtonSegment(
                        value: _AuthMode.otp,
                        label: Text(
                          DbesStrings.get(_lang, 'otpSignInTitle'),
                          maxLines: 1,
                          overflow: TextOverflow.ellipsis,
                          style: const TextStyle(fontSize: 12),
                        ),
                      ),
                      ButtonSegment(
                        value: _AuthMode.register,
                        label: Text(
                          DbesStrings.get(_lang, 'registerTitle'),
                          maxLines: 1,
                          overflow: TextOverflow.ellipsis,
                          style: const TextStyle(fontSize: 12),
                        ),
                      ),
                    ],
                    selected: {_authMode},
                    onSelectionChanged: (s) => setState(() => _authMode = s.first),
                  ),
                  const SizedBox(height: 16),
                  if (_authMode == _AuthMode.password) ...[
                    TextField(
                      controller: _loginEmailCtrl,
                      decoration: const InputDecoration(
                        labelText: 'Advocate Email (Demo)',
                        hintText: 'advocate.arjun@dbes.demo',
                        border: OutlineInputBorder(),
                      ),
                    ),
                    const SizedBox(height: 12),
                    TextField(
                      controller: _loginPassCtrl,
                      obscureText: true,
                      decoration: const InputDecoration(
                        labelText: 'Password',
                        border: OutlineInputBorder(),
                      ),
                    ),
                    const SizedBox(height: 16),
                    FilledButton(
                      onPressed: _handleSignIn,
                      style: FilledButton.styleFrom(backgroundColor: DbesTheme.navyPrimary),
                      child: const Text('Sign In to DBES Voter'),
                    ),
                    const SizedBox(height: 10),
                    const Text(
                      'Local demo advocate credentials are generated in D:\\DBES\\.runtime\\LOCAL_DEMO_CREDENTIALS.txt',
                      style: TextStyle(fontSize: 11, color: Colors.grey),
                    ),
                  ] else if (_authMode == _AuthMode.otp) ...[
                    const Text(
                      'Enter your demo Gmail/Email (or CoP Ref) and Mobile Number to simulate local OTP access (no real SMS sent).',
                      style: TextStyle(fontSize: 12),
                    ),
                    const SizedBox(height: 10),
                    TextField(
                      controller: _otpEmailCtrl,
                      decoration: const InputDecoration(
                        labelText: 'Email / Gmail (Demo)',
                        hintText: 'advocate.arjun@dbes.demo',
                        border: OutlineInputBorder(),
                      ),
                    ),
                    const SizedBox(height: 10),
                    TextField(
                      controller: _otpCopCtrl,
                      decoration: const InputDecoration(
                        labelText: 'CoP Reference (Optional)',
                        hintText: 'COP/DEMO/2014/101',
                        border: OutlineInputBorder(),
                      ),
                    ),
                    const SizedBox(height: 10),
                    TextField(
                      controller: _otpPhoneCtrl,
                      decoration: const InputDecoration(
                        labelText: 'Mobile Number (Demo)',
                        hintText: '+91-90000-11001',
                        border: OutlineInputBorder(),
                      ),
                    ),
                    const SizedBox(height: 12),
                    FilledButton(
                      onPressed: () => _handleRequestOtp(),
                      style: FilledButton.styleFrom(backgroundColor: DbesTheme.navyPrimary),
                      child: Text(DbesStrings.get(_lang, 'sendDemoOtp')),
                    ),
                    if (_simulatedOtpPreview != null) ...[
                      const SizedBox(height: 10),
                      Container(
                        padding: const EdgeInsets.all(10),
                        decoration: BoxDecoration(
                          color: const Color(0xFFECFDF5),
                          border: Border.all(color: const Color(0xFF047857)),
                          borderRadius: BorderRadius.circular(8),
                        ),
                        child: Text(
                          'Simulated Demo OTP (No Real SMS Sent): $_simulatedOtpPreview',
                          style: const TextStyle(fontWeight: FontWeight.bold, fontSize: 13, color: Color(0xFF065F46)),
                        ),
                      ),
                      const SizedBox(height: 10),
                      TextField(
                        controller: _otpCodeCtrl,
                        keyboardType: TextInputType.number,
                        maxLength: 6,
                        decoration: const InputDecoration(
                          labelText: 'Enter 6-Digit OTP',
                          border: OutlineInputBorder(),
                        ),
                      ),
                      const SizedBox(height: 8),
                      FilledButton(
                        onPressed: () => _handleVerifyOtp(),
                        style: FilledButton.styleFrom(backgroundColor: const Color(0xFF047857)),
                        child: Text(DbesStrings.get(_lang, 'verifyDemoOtp')),
                      ),
                    ],
                  ] else ...[
                    DropdownButtonFormField<String>(
                      initialValue: _regJur,
                      isExpanded: true,
                      decoration: const InputDecoration(labelText: 'Jurisdiction', border: OutlineInputBorder()),
                      items: const [
                        DropdownMenuItem(
                          value: 'GBA',
                          child: Text('Ghaziabad Bar Association (GBA)', overflow: TextOverflow.ellipsis),
                        ),
                        DropdownMenuItem(
                          value: 'BCUP',
                          child: Text('Bar Council of Uttar Pradesh (BCUP)', overflow: TextOverflow.ellipsis),
                        ),
                      ],
                      onChanged: (v) => setState(() => _regJur = v ?? 'GBA'),
                    ),
                    const SizedBox(height: 10),
                    TextField(
                      controller: _regNameCtrl,
                      decoration: const InputDecoration(labelText: 'Full Name (Demo)', border: OutlineInputBorder()),
                    ),
                    const SizedBox(height: 10),
                    TextField(
                      controller: _regEmailCtrl,
                      decoration: const InputDecoration(labelText: 'Email / Gmail (Demo)', border: OutlineInputBorder()),
                    ),
                    const SizedBox(height: 10),
                    TextField(
                      controller: _regPhoneCtrl,
                      decoration: const InputDecoration(
                        labelText: 'Mobile Number (Demo, Optional)',
                        hintText: '+91-90000-11099',
                        border: OutlineInputBorder(),
                      ),
                    ),
                    const SizedBox(height: 10),
                    TextField(
                      controller: _regEnrollCtrl,
                      decoration: const InputDecoration(
                        labelText: 'Bar Enrollment Reference (Fictional Demo)',
                        hintText: 'UP/DEMO/GBA/9001',
                        border: OutlineInputBorder(),
                      ),
                    ),
                    const SizedBox(height: 10),
                    TextField(
                      controller: _regCityCtrl,
                      decoration: const InputDecoration(labelText: 'Practice City', border: OutlineInputBorder()),
                    ),
                    const SizedBox(height: 10),
                    TextField(
                      controller: _regPassCtrl,
                      obscureText: true,
                      decoration: const InputDecoration(labelText: 'Password (min 10 chars)', border: OutlineInputBorder()),
                    ),
                    const SizedBox(height: 14),
                    FilledButton(
                      onPressed: _handleRegister,
                      style: FilledButton.styleFrom(backgroundColor: DbesTheme.navyPrimary),
                      child: const Text('Submit Demo Registration'),
                    ),
                  ],
                  const SizedBox(height: 16),
                  _buildServerConfigCard(),
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }

  Widget _buildServerConfigCard() {
    return Card(
      elevation: 0,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(8),
        side: BorderSide(color: Theme.of(context).dividerColor),
      ),
      child: Padding(
        padding: const EdgeInsets.all(12),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            const Text(
              'Laptop Backend Server URL (Wi-Fi LAN / Local)',
              style: TextStyle(fontWeight: FontWeight.bold, fontSize: 12),
            ),
            const SizedBox(height: 6),
            TextField(
              controller: _serverUrlCtrl,
              decoration: const InputDecoration(
                isDense: true,
                hintText: 'http://192.168.1.6:8000/api/v1',
                border: OutlineInputBorder(),
              ),
            ),
            const SizedBox(height: 8),
            OutlinedButton.icon(
              onPressed: _loading ? null : _handleSaveAndTestServerUrl,
              icon: const Icon(Icons.wifi_tethering, size: 16),
              label: const Text('Connect & Sync Server'),
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildAuthenticatedBody() {
    switch (_tabIndex) {
      case 0:
        return _buildProfileAndDocsTab();
      case 1:
        return _buildElectionsTab();
      case 2:
        return _buildComplaintsAndAppealsTab();
      default:
        return _buildSettingsTab();
    }
  }

  Widget _buildProfileAndDocsTab() {
    final adv = _advocate;
    if (adv == null) {
      return const Center(child: Text('Loading advocate profile...'));
    }
    final docs = (adv['documents'] as List<dynamic>? ?? []);
    return ListView(
      padding: const EdgeInsets.all(16),
      children: [
        Card(
          child: Padding(
            padding: const EdgeInsets.all(16),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  _lang == 'hi' ? (adv['full_name_hi'] ?? adv['full_name']) : adv['full_name'],
                  style: const TextStyle(fontSize: 18, fontWeight: FontWeight.bold),
                ),
                const SizedBox(height: 4),
                Text(
                  '${adv['jurisdiction_code']} • Enrollment: ${adv['bar_enrollment_number']} • CoP: ${adv['cop_number'] ?? 'Pending'}',
                  style: const TextStyle(fontSize: 12),
                ),
                const SizedBox(height: 2),
                Text(
                  'Email: ${adv['email']} • Phone: ${adv['phone_masked'] ?? 'Not linked yet'}',
                  style: const TextStyle(fontSize: 12),
                ),
                const SizedBox(height: 12),
                Wrap(
                  spacing: 10,
                  runSpacing: 8,
                  children: [
                    Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(DbesStrings.get(_lang, 'verificationStatus'), style: const TextStyle(fontSize: 11)),
                        const SizedBox(height: 4),
                        _buildStatusPill(adv['verification_status'].toString()),
                      ],
                    ),
                    Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(DbesStrings.get(_lang, 'eligibilityStatus'), style: const TextStyle(fontSize: 11)),
                        const SizedBox(height: 4),
                        _buildStatusPill(adv['eligibility_status'].toString()),
                      ],
                    ),
                  ],
                ),
                if (adv['status_note'] != null) ...[
                  const SizedBox(height: 10),
                  Text('Human Scrutiny Note: ${adv['status_note']}', style: const TextStyle(fontSize: 12)),
                ],
                const SizedBox(height: 8),
                Text(
                  DbesStrings.get(_lang, 'noVotingNotice'),
                  style: const TextStyle(fontSize: 11, fontStyle: FontStyle.italic),
                ),
              ],
            ),
          ),
        ),
        const SizedBox(height: 12),
        Card(
          child: Padding(
            padding: const EdgeInsets.all(16),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                const Text('Edit Advocate Profile (Demo)', style: TextStyle(fontWeight: FontWeight.bold)),
                const SizedBox(height: 10),
                TextField(controller: _editNameCtrl, decoration: const InputDecoration(labelText: 'Full Name (Demo)', border: OutlineInputBorder())),
                const SizedBox(height: 8),
                TextField(controller: _editEmailCtrl, decoration: const InputDecoration(labelText: 'Email / Gmail (Demo)', border: OutlineInputBorder())),
                const SizedBox(height: 8),
                TextField(
                  controller: _editPhoneCtrl,
                  decoration: InputDecoration(
                    labelText: 'Mobile Number (Demo, e.g. +91-90000-11001)',
                    hintText: adv['phone_masked'] != null
                        ? 'Current: ${adv['phone_masked']} (enter digits to update/verify)'
                        : '+91-90000-11001',
                    border: const OutlineInputBorder(),
                  ),
                ),
                const SizedBox(height: 8),
                TextField(controller: _editCityCtrl, decoration: const InputDecoration(labelText: 'Practice City', border: OutlineInputBorder())),
                const SizedBox(height: 8),
                TextField(controller: _editChamberCtrl, decoration: const InputDecoration(labelText: 'Chamber Address (Demo)', border: OutlineInputBorder())),
                const SizedBox(height: 8),
                TextField(controller: _editCopCtrl, decoration: const InputDecoration(labelText: 'CoP Reference (Demo)', border: OutlineInputBorder())),
                const SizedBox(height: 10),
                Wrap(
                  spacing: 8,
                  runSpacing: 8,
                  children: [
                    FilledButton(
                      onPressed: _loading
                          ? null
                          : () => _runAsyncAction(() async {
                                await _api.updateMyProfile({
                                  'full_name': _editNameCtrl.text,
                                  'email': _editEmailCtrl.text,
                                  if (_editPhoneCtrl.text.trim().isNotEmpty)
                                    'phone_number_demo': _editPhoneCtrl.text.trim(),
                                  'practice_city': _editCityCtrl.text,
                                  'chamber_address_demo': _editChamberCtrl.text,
                                  'cop_number': _editCopCtrl.text,
                                });
                                setState(() => _statusMessage = 'Profile & contact information updated.');
                                await _loadAuthenticatedData();
                              }),
                      child: const Text('Save Profile Changes'),
                    ),
                    OutlinedButton(
                      onPressed: () => _handleRequestOtp(fromProfile: true),
                      child: const Text('Verify Mobile via Demo OTP'),
                    ),
                  ],
                ),
                if (_simulatedOtpPreview != null) ...[
                  const SizedBox(height: 10),
                  Text('Simulated OTP: $_simulatedOtpPreview (no real SMS sent)',
                      style: const TextStyle(fontSize: 12, fontWeight: FontWeight.bold)),
                  const SizedBox(height: 6),
                  Row(
                    children: [
                      Expanded(
                        child: TextField(
                          controller: _otpCodeCtrl,
                          maxLength: 6,
                          decoration: const InputDecoration(labelText: 'Enter 6-digit OTP', border: OutlineInputBorder()),
                        ),
                      ),
                      const SizedBox(width: 8),
                      FilledButton(
                        onPressed: () => _handleVerifyOtp(fromProfile: true),
                        child: const Text('OK'),
                      ),
                    ],
                  ),
                ],
              ],
            ),
          ),
        ),
        const SizedBox(height: 12),
        Card(
          child: Padding(
            padding: const EdgeInsets.all(16),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(DbesStrings.get(_lang, 'uploadDemoDoc'), style: const TextStyle(fontWeight: FontWeight.bold)),
                const SizedBox(height: 8),
                DropdownButtonFormField<String>(
                  initialValue: _docType,
                  isExpanded: true,
                  decoration: const InputDecoration(border: OutlineInputBorder()),
                  items: const [
                    DropdownMenuItem(
                      value: 'enrollment_certificate',
                      child: Text('Enrollment Certificate (Fictional Demo)', overflow: TextOverflow.ellipsis),
                    ),
                    DropdownMenuItem(
                      value: 'cop_certificate',
                      child: Text('CoP Certificate (Fictional Demo)', overflow: TextOverflow.ellipsis),
                    ),
                    DropdownMenuItem(
                      value: 'bar_dues_receipt_demo',
                      child: Text('Bar Dues Receipt (Fictional Demo)', overflow: TextOverflow.ellipsis),
                    ),
                    DropdownMenuItem(
                      value: 'residence_declaration_demo',
                      child: Text('Chamber / Residence Demo', overflow: TextOverflow.ellipsis),
                    ),
                  ],
                  onChanged: (v) => setState(() => _docType = v ?? 'enrollment_certificate'),
                ),
                const SizedBox(height: 8),
                FilledButton.icon(
                  onPressed: _handleUploadDemoDoc,
                  icon: const Icon(Icons.upload_file),
                  label: const Text('Upload Sample Fictional Document'),
                ),
                const Divider(height: 24),
                Text('${DbesStrings.get(_lang, 'myPapersTitle')} (${docs.length})',
                    style: const TextStyle(fontWeight: FontWeight.bold, fontSize: 13)),
                ...docs.map((d) => ListTile(
                      dense: true,
                      contentPadding: EdgeInsets.zero,
                      title: Text('${d['document_type']} (${d['original_filename']})'),
                      subtitle: Text('Review: ${d['review_status']}'),
                      trailing: OutlinedButton(
                        onPressed: () => _handleViewPaper(Map<String, dynamic>.from(d as Map)),
                        child: Text(DbesStrings.get(_lang, 'viewPaper')),
                      ),
                    )),
              ],
            ),
          ),
        ),
      ],
    );
  }

  Widget _buildElectionsTab() {
    return ListView(
      padding: const EdgeInsets.all(16),
      children: [
        const Text('Elections & Calendar', style: TextStyle(fontSize: 16, fontWeight: FontWeight.bold)),
        const SizedBox(height: 8),
        ..._elections.map((el) {
          final events = (el['schedule_events'] as List<dynamic>? ?? []);
          return Card(
            child: Padding(
              padding: const EdgeInsets.all(14),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text('${el['jurisdiction_code']} • ${_lang == 'hi' ? el['title_hi'] : el['title_en']}',
                      style: const TextStyle(fontWeight: FontWeight.bold)),
                  const SizedBox(height: 4),
                  Text('Stage: ${el['status']}', style: const TextStyle(fontSize: 12)),
                  ...events.map((ev) => Padding(
                        padding: const EdgeInsets.only(top: 4),
                        child: Text('• ${ev['date']}: ${_lang == 'hi' ? ev['stage_hi'] : ev['stage_en']}', style: const TextStyle(fontSize: 12)),
                      )),
                ],
              ),
            ),
          );
        }),
        const SizedBox(height: 16),
        Card(
          child: Padding(
            padding: const EdgeInsets.all(14),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                const Text(
                  'Submit Candidate Nomination (Demo — Human Scrutiny)',
                  style: TextStyle(fontSize: 15, fontWeight: FontWeight.bold),
                ),
                const SizedBox(height: 8),
                if (_elections.isNotEmpty)
                  DropdownButtonFormField<String>(
                    key: ValueKey(_elections.any((e) => e['id']?.toString() == _nomElectionId)
                        ? _nomElectionId
                        : _elections.first['id']?.toString()),
                    initialValue: _elections.any((e) => e['id']?.toString() == _nomElectionId)
                        ? _nomElectionId
                        : _elections.first['id']?.toString(),
                    decoration: const InputDecoration(labelText: 'Election', border: OutlineInputBorder()),
                    isExpanded: true,
                    items: _elections
                        .map(
                          (e) => DropdownMenuItem<String>(
                            value: e['id']?.toString(),
                            child: Text(
                              '${e['jurisdiction_code']} • ${_lang == 'hi' ? e['title_hi'] : e['title_en']}',
                              overflow: TextOverflow.ellipsis,
                            ),
                          ),
                        )
                        .toList(),
                    onChanged: (v) => setState(() => _nomElectionId = v),
                  ),
                const SizedBox(height: 8),
                TextField(
                  controller: _nomPostCodeCtrl,
                  decoration: const InputDecoration(
                    labelText: 'Post Code',
                    hintText: 'MEMBER_EXEC / SECRETARY',
                    border: OutlineInputBorder(),
                  ),
                ),
                const SizedBox(height: 8),
                TextField(
                  controller: _nomPostTitleEnCtrl,
                  decoration: const InputDecoration(
                    labelText: 'Post Title (Demo)',
                    border: OutlineInputBorder(),
                  ),
                ),
                const SizedBox(height: 8),
                TextField(
                  controller: _nomProposerCtrl,
                  decoration: const InputDecoration(
                    labelText: 'Proposer Enrollment Ref (Verified Advocate)',
                    hintText: 'UP/DEMO/GBA/1002',
                    border: OutlineInputBorder(),
                  ),
                ),
                const SizedBox(height: 8),
                TextField(
                  controller: _nomSeconderCtrl,
                  decoration: const InputDecoration(
                    labelText: 'Seconder Enrollment Ref (Verified Advocate)',
                    hintText: 'UP/DEMO/GBA/1003',
                    border: OutlineInputBorder(),
                  ),
                ),
                const SizedBox(height: 8),
                TextField(
                  controller: _nomManifestoCtrl,
                  maxLines: 2,
                  decoration: const InputDecoration(
                    labelText: 'Manifesto Summary (Demo, >=10 chars)',
                    border: OutlineInputBorder(),
                  ),
                ),
                const SizedBox(height: 10),
                FilledButton(
                  onPressed: _loading ? null : _handleSubmitNomination,
                  style: FilledButton.styleFrom(backgroundColor: DbesTheme.navyPrimary),
                  child: const Text('Submit Nomination for Human Scrutiny'),
                ),
              ],
            ),
          ),
        ),
        if (_nominations.isNotEmpty) ...[
          const SizedBox(height: 12),
          const Text('My Submitted Nominations', style: TextStyle(fontSize: 16, fontWeight: FontWeight.bold)),
          const SizedBox(height: 6),
          ..._nominations.map((n) => Card(
                child: ListTile(
                  title: Text('${n['post_title_en']} (${n['post_code']})'),
                  subtitle: Text(
                    'Status: ${n['scrutiny_status']} • Proposer: ${n['proposer_advocate_ref']}\nReason: ${n['scrutiny_reason'] ?? 'Awaiting human scrutiny'}',
                  ),
                  isThreeLine: true,
                ),
              )),
        ],
        const SizedBox(height: 16),
        const Text('Approved Candidate Directory', style: TextStyle(fontSize: 16, fontWeight: FontWeight.bold)),
        const SizedBox(height: 8),
        ..._candidates.map((c) => Card(
              child: ListTile(
                title: Text(_lang == 'hi' ? c['display_name_hi'] : c['display_name_en']),
                subtitle: Text('${c['jurisdiction_code']} • ${_lang == 'hi' ? c['post_title_hi'] : c['post_title_en']}\n${_lang == 'hi' ? c['manifesto_summary_hi'] : c['manifesto_summary_en']}'),
                isThreeLine: true,
              ),
            )),
        const SizedBox(height: 16),
        const Text('Official Notices', style: TextStyle(fontSize: 16, fontWeight: FontWeight.bold)),
        const SizedBox(height: 8),
        ..._notices.map((n) => Card(
              child: ListTile(
                title: Text(_lang == 'hi' ? n['title_hi'] : n['title_en']),
                subtitle: Text('${n['notice_number']} — ${_lang == 'hi' ? n['body_hi'] : n['body_en']}'),
              ),
            )),
      ],
    );
  }

  Widget _buildComplaintsAndAppealsTab() {
    final jurId = _advocate?['primary_jurisdiction_id']?.toString();
    final advId = _advocate?['id']?.toString();
    return ListView(
      padding: const EdgeInsets.all(16),
      children: [
        Card(
          child: Padding(
            padding: const EdgeInsets.all(14),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(DbesStrings.get(_lang, 'submitComplaint'), style: const TextStyle(fontWeight: FontWeight.bold)),
                const SizedBox(height: 8),
                DropdownButtonFormField<String>(
                  initialValue: _compCategory,
                  isExpanded: true,
                  decoration: const InputDecoration(border: OutlineInputBorder()),
                  items: const [
                    DropdownMenuItem(value: 'roll_error', child: Text('Electoral Roll Error', overflow: TextOverflow.ellipsis)),
                    DropdownMenuItem(value: 'nomination_dispute', child: Text('Nomination Dispute', overflow: TextOverflow.ellipsis)),
                    DropdownMenuItem(value: 'accessibility_issue', child: Text('Accessibility Issue', overflow: TextOverflow.ellipsis)),
                    DropdownMenuItem(value: 'technical_issue', child: Text('Technical Issue', overflow: TextOverflow.ellipsis)),
                  ],
                  onChanged: (v) => setState(() => _compCategory = v ?? 'roll_error'),
                ),
                const SizedBox(height: 8),
                TextField(controller: _compTitleCtrl, decoration: const InputDecoration(labelText: 'Complaint Title', border: OutlineInputBorder())),
                const SizedBox(height: 8),
                TextField(controller: _compDescCtrl, maxLines: 2, decoration: const InputDecoration(labelText: 'Confidential Details', border: OutlineInputBorder())),
                const SizedBox(height: 8),
                FilledButton(
                  onPressed: jurId == null || _loading
                      ? null
                      : () => _runAsyncAction(() async {
                            final res = await _api.submitComplaint({
                              'jurisdiction_id': jurId,
                              'category': _compCategory,
                              'title': _compTitleCtrl.text,
                              'description': _compDescCtrl.text,
                              'is_confidential': true,
                            });
                            _compTitleCtrl.clear();
                            _compDescCtrl.clear();
                            setState(() => _statusMessage = 'Complaint registered: ${res['tracking_code']}');
                            await _loadAuthenticatedData();
                          }),
                  child: const Text('Submit Confidential Complaint'),
                ),
              ],
            ),
          ),
        ),
        const SizedBox(height: 12),
        Text('Tracked Complaints (${_complaints.length})', style: const TextStyle(fontWeight: FontWeight.bold)),
        ..._complaints.map((c) => Card(
              child: ListTile(
                title: Text('${c['tracking_code']} — ${c['title']}'),
                subtitle: Text('Status: ${c['status']} • ${c['resolution_note'] ?? 'Under confidential handling'}'),
              ),
            )),
        const SizedBox(height: 16),
        Card(
          child: Padding(
            padding: const EdgeInsets.all(14),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(DbesStrings.get(_lang, 'submitAppeal'), style: const TextStyle(fontWeight: FontWeight.bold)),
                const SizedBox(height: 8),
                TextField(
                  controller: _appealGroundsCtrl,
                  maxLines: 2,
                  decoration: const InputDecoration(labelText: 'Appeal Grounds', border: OutlineInputBorder()),
                ),
                const SizedBox(height: 8),
                FilledButton(
                  onPressed: advId == null || _loading
                      ? null
                      : () => _runAsyncAction(() async {
                            await _api.submitAppeal({
                              'source_decision_type': 'verification',
                              'source_decision_id': advId,
                              'grounds': _appealGroundsCtrl.text,
                              'evidence_reference': 'VOTER-APP-APPEAL-DEMO',
                            });
                            _appealGroundsCtrl.clear();
                            setState(() => _statusMessage = 'Appeal submitted while preserving prior decision snapshot.');
                            await _loadAuthenticatedData();
                          }),
                  child: const Text('Submit Appeal'),
                ),
              ],
            ),
          ),
        ),
        const SizedBox(height: 8),
        Text('My Appeals (${_appeals.length})', style: const TextStyle(fontWeight: FontWeight.bold)),
        ..._appeals.map((a) => Card(
              child: ListTile(
                title: Text('Appeal (${a['source_decision_type']})'),
                subtitle: Text('Status: ${a['status']} • Prior snapshot preserved'),
              ),
            )),
      ],
    );
  }

  Widget _buildSettingsTab() {
    return ListView(
      padding: const EdgeInsets.all(16),
      children: [
        Text('Notification Centre (${_notifications.length})', style: const TextStyle(fontSize: 16, fontWeight: FontWeight.bold)),
        const SizedBox(height: 6),
        ..._notifications.map((n) => Card(
              child: ListTile(
                title: Text(_lang == 'hi' ? n['title_hi'] : n['title_en']),
                subtitle: Text(_lang == 'hi' ? n['body_hi'] : n['body_en']),
                trailing: n['is_read'] == true
                    ? const Icon(Icons.done_all, size: 18)
                    : TextButton(
                        onPressed: () async {
                          await _api.markNotificationRead(n['id'].toString());
                          await _loadAuthenticatedData();
                        },
                        child: const Text('Mark Read'),
                      ),
              ),
            )),
        const SizedBox(height: 16),
        Card(
          child: Padding(
            padding: const EdgeInsets.all(14),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(DbesStrings.get(_lang, 'accessibilityTitle'), style: const TextStyle(fontWeight: FontWeight.bold)),
                SwitchListTile(
                  title: const Text('High Contrast Display Mode'),
                  value: _highContrast,
                  onChanged: (v) async {
                    setState(() => _highContrast = v);
                    await _api.updateMyProfile({'accessibility_high_contrast': v}).catchError((_) => <String, dynamic>{});
                  },
                ),
                Text('Text Size Scale: ${_fontScale.toStringAsFixed(2)}x'),
                Slider(
                  min: 0.9,
                  max: 1.4,
                  divisions: 5,
                  value: _fontScale,
                  onChanged: (v) => setState(() => _fontScale = v),
                  onChangeEnd: (v) => _api.updateMyProfile({'accessibility_font_scale': v}).catchError((_) => <String, dynamic>{}),
                ),
              ],
            ),
          ),
        ),
        const SizedBox(height: 12),
        Card(
          child: Padding(
            padding: const EdgeInsets.all(14),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(DbesStrings.get(_lang, 'securityTitle'), style: const TextStyle(fontWeight: FontWeight.bold)),
                const SizedBox(height: 8),
                TextField(controller: _currPwCtrl, obscureText: true, decoration: const InputDecoration(labelText: 'Current Password', border: OutlineInputBorder())),
                const SizedBox(height: 8),
                TextField(controller: _newPwCtrl, obscureText: true, decoration: const InputDecoration(labelText: 'New Password', border: OutlineInputBorder())),
                const SizedBox(height: 8),
                Wrap(
                  spacing: 8,
                  children: [
                    FilledButton(
                      onPressed: _loading
                          ? null
                          : () => _runAsyncAction(() async {
                                await _api.changePassword(_currPwCtrl.text, _newPwCtrl.text);
                                _currPwCtrl.clear();
                                _newPwCtrl.clear();
                                setState(() => _statusMessage = 'Password updated securely.');
                              }),
                      child: const Text('Update Password'),
                    ),
                    OutlinedButton(
                      onPressed: _loading
                          ? null
                          : () => _runAsyncAction(() async {
                                final res = await _api.setupMfa();
                                setState(() => _mfaSecretPreview = res['totp_secret']?.toString());
                              }),
                      child: const Text('Configure TOTP MFA'),
                    ),
                    OutlinedButton(
                      onPressed: _loading
                          ? null
                          : () => _runAsyncAction(() async {
                                await _api.logout();
                                setState(() {
                                  _isAuthenticated = false;
                                  _advocate = null;
                                });
                              }),
                      child: const Text('Sign Out'),
                    ),
                  ],
                ),
                if (_mfaSecretPreview != null) ...[
                  const SizedBox(height: 8),
                  SelectableText('TOTP Secret (Demo Setup): $_mfaSecretPreview', style: const TextStyle(fontFamily: 'monospace', fontSize: 12)),
                ],
              ],
            ),
          ),
        ),
        const SizedBox(height: 12),
        _buildServerConfigCard(),
      ],
    );
  }
}
