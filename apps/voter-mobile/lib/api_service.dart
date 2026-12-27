import 'dart:convert';
import 'package:flutter/foundation.dart';
import 'package:http/http.dart' as http;

class ApiException implements Exception {
  final int statusCode;
  final String message;

  ApiException(this.statusCode, this.message);

  @override
  String toString() => message;
}

class DbesVoterApi {
  static const Duration _reqTimeout = Duration(seconds: 12);
  String baseUrl;
  String? accessToken;

  static bool _isLocalOrLanHost(String host) {
    if (host.isEmpty) return false;
    if (host == '127.0.0.1' || host == 'localhost') return true;
    final lan = RegExp(r'^(10\.|192\.168\.|172\.(1[6-9]|2\d|3[0-1])\.)');
    return lan.hasMatch(host);
  }

  static String _defaultBaseUrl() {
    const envUrl = String.fromEnvironment('DBES_API_URL', defaultValue: '');
    if (envUrl.isNotEmpty) return envUrl;
    if (kIsWeb) {
      final host = Uri.base.host.isNotEmpty ? Uri.base.host : '127.0.0.1';
      if (_isLocalOrLanHost(host) && Uri.base.scheme != 'https') {
        return 'http://$host:8000/api/v1';
      }
      // On HTTPS cloud hosts (e.g. GitHub Pages / Vercel), never fire mixed-content http://<host>:8000 requests
      return '';
    }
    if (defaultTargetPlatform == TargetPlatform.windows ||
        defaultTargetPlatform == TargetPlatform.linux ||
        defaultTargetPlatform == TargetPlatform.macOS) {
      return 'http://127.0.0.1:8000/api/v1';
    }
    // Default laptop Wi-Fi LAN server address for Android/iOS mobile apps (editable in app UI)
    return 'http://192.168.1.6:8000/api/v1';
  }

  DbesVoterApi({String? baseUrl}) : baseUrl = baseUrl ?? _defaultBaseUrl();

  Future<Map<String, dynamic>> checkServerHealth() async {
    final resp = await http.get(Uri.parse('$baseUrl/health/ready')).timeout(const Duration(seconds: 6));
    return await _handleResponse(resp) as Map<String, dynamic>;
  }

  Map<String, String> _headers({bool withJson = true}) {
    final headers = <String, String>{};
    if (withJson) headers['Content-Type'] = 'application/json';
    if (accessToken != null) headers['Authorization'] = 'Bearer $accessToken';
    return headers;
  }

  Future<dynamic> _handleResponse(http.Response resp) async {
    dynamic decoded;
    try {
      decoded = jsonDecode(utf8.decode(resp.bodyBytes));
    } catch (_) {
      decoded = resp.body;
    }
    if (resp.statusCode >= 200 && resp.statusCode < 300) {
      return decoded;
    }
    if (decoded is Map && decoded['error'] is Map) {
      throw ApiException(
        resp.statusCode,
        decoded['error']['message_en']?.toString() ?? 'Request failed',
      );
    }
    throw ApiException(resp.statusCode, 'HTTP ${resp.statusCode}');
  }

  Future<Map<String, dynamic>> login(String email, String password) async {
    final resp = await http
        .post(
          Uri.parse('$baseUrl/auth/login'),
          headers: _headers(),
          body: jsonEncode({'email': email.trim(), 'password': password}),
        )
        .timeout(_reqTimeout);
    final data = await _handleResponse(resp) as Map<String, dynamic>;
    accessToken = data['access_token'] as String?;
    return data;
  }

  Future<Map<String, dynamic>> registerAdvocate(Map<String, dynamic> payload) async {
    final resp = await http
        .post(
          Uri.parse('$baseUrl/auth/register'),
          headers: _headers(),
          body: jsonEncode(payload),
        )
        .timeout(_reqTimeout);
    final data = await _handleResponse(resp) as Map<String, dynamic>;
    accessToken = data['access_token'] as String?;
    return data;
  }

  Future<void> logout() async {
    if (accessToken == null) return;
    await http
        .post(Uri.parse('$baseUrl/auth/logout'), headers: _headers())
        .timeout(_reqTimeout)
        .catchError((_) => http.Response('', 200));
    accessToken = null;
  }

  Future<Map<String, dynamic>> getMyAdvocateProfile() async {
    final resp = await http.get(Uri.parse('$baseUrl/advocates/me'), headers: _headers()).timeout(_reqTimeout);
    return await _handleResponse(resp) as Map<String, dynamic>;
  }

  Future<Map<String, dynamic>> updateMyProfile(Map<String, dynamic> patch) async {
    final resp = await http
        .patch(
          Uri.parse('$baseUrl/advocates/me'),
          headers: _headers(),
          body: jsonEncode(patch),
        )
        .timeout(_reqTimeout);
    return await _handleResponse(resp) as Map<String, dynamic>;
  }

  Future<Map<String, dynamic>> uploadDemoDocument({
    required String docType,
    required String filename,
    required List<int> bytes,
  }) async {
    final req = http.MultipartRequest('POST', Uri.parse('$baseUrl/advocates/me/documents'));
    if (accessToken != null) {
      req.headers['Authorization'] = 'Bearer $accessToken';
    }
    req.fields['document_type'] = docType;
    req.fields['is_fictional_demo'] = 'true';
    req.files.add(http.MultipartFile.fromBytes('file', bytes, filename: filename));
    final streamed = await req.send().timeout(_reqTimeout);
    final resp = await http.Response.fromStream(streamed).timeout(_reqTimeout);
    return await _handleResponse(resp) as Map<String, dynamic>;
  }

  Future<List<dynamic>> getPublicElections() async {
    final resp = await http.get(Uri.parse('$baseUrl/public/elections'), headers: _headers());
    return await _handleResponse(resp) as List<dynamic>;
  }

  Future<List<dynamic>> getPublicCandidates() async {
    final resp = await http.get(Uri.parse('$baseUrl/public/candidates'), headers: _headers());
    return await _handleResponse(resp) as List<dynamic>;
  }

  Future<List<dynamic>> getPublicNotices() async {
    final resp = await http.get(Uri.parse('$baseUrl/public/notices'), headers: _headers());
    final data = await _handleResponse(resp) as Map<String, dynamic>;
    return data['items'] as List<dynamic>;
  }

  Future<List<dynamic>> getMyComplaints() async {
    final resp = await http.get(Uri.parse('$baseUrl/complaints/'), headers: _headers());
    return await _handleResponse(resp) as List<dynamic>;
  }

  Future<Map<String, dynamic>> submitComplaint(Map<String, dynamic> body) async {
    final resp = await http
        .post(
          Uri.parse('$baseUrl/complaints/'),
          headers: _headers(),
          body: jsonEncode(body),
        )
        .timeout(_reqTimeout);
    return await _handleResponse(resp) as Map<String, dynamic>;
  }

  Future<List<dynamic>> getMyAppeals() async {
    final resp = await http.get(Uri.parse('$baseUrl/appeals/'), headers: _headers()).timeout(_reqTimeout);
    return await _handleResponse(resp) as List<dynamic>;
  }

  Future<Map<String, dynamic>> submitAppeal(Map<String, dynamic> body) async {
    final resp = await http
        .post(
          Uri.parse('$baseUrl/appeals/'),
          headers: _headers(),
          body: jsonEncode(body),
        )
        .timeout(_reqTimeout);
    return await _handleResponse(resp) as Map<String, dynamic>;
  }

  Future<List<dynamic>> getNotifications() async {
    final resp = await http.get(Uri.parse('$baseUrl/notifications/'), headers: _headers());
    return await _handleResponse(resp) as List<dynamic>;
  }

  Future<void> markNotificationRead(String id) async {
    final resp = await http.post(Uri.parse('$baseUrl/notifications/$id/read'), headers: _headers());
    await _handleResponse(resp);
  }

  Future<void> changePassword(String currentPassword, String newPassword) async {
    final resp = await http.post(
      Uri.parse('$baseUrl/auth/me/change-password'),
      headers: _headers(),
      body: jsonEncode({'current_password': currentPassword, 'new_password': newPassword}),
    );
    await _handleResponse(resp);
  }

  Future<Map<String, dynamic>> setupMfa() async {
    final resp = await http.post(Uri.parse('$baseUrl/auth/mfa/setup'), headers: _headers());
    return await _handleResponse(resp) as Map<String, dynamic>;
  }

  Future<Map<String, dynamic>> requestDemoOtp({
    String? email,
    String? copNumber,
    required String phoneNumber,
  }) async {
    final resp = await http
        .post(
          Uri.parse('$baseUrl/auth/otp/request'),
          headers: _headers(),
          body: jsonEncode({
            if (email != null && email.trim().isNotEmpty) 'email': email.trim(),
            if (copNumber != null && copNumber.trim().isNotEmpty) 'cop_number': copNumber.trim(),
            'phone_number': phoneNumber.trim(),
          }),
        )
        .timeout(_reqTimeout);
    return await _handleResponse(resp) as Map<String, dynamic>;
  }

  Future<Map<String, dynamic>> verifyDemoOtp({
    String? email,
    String? copNumber,
    required String phoneNumber,
    required String otpCode,
  }) async {
    final resp = await http
        .post(
          Uri.parse('$baseUrl/auth/otp/verify'),
          headers: _headers(),
          body: jsonEncode({
            if (email != null && email.trim().isNotEmpty) 'email': email.trim(),
            if (copNumber != null && copNumber.trim().isNotEmpty) 'cop_number': copNumber.trim(),
            'phone_number': phoneNumber.trim(),
            'otp_code': otpCode.trim(),
          }),
        )
        .timeout(_reqTimeout);
    final data = await _handleResponse(resp) as Map<String, dynamic>;
    if (data['access_token'] != null) {
      accessToken = data['access_token'] as String?;
    }
    return data;
  }

  Future<String> fetchDocumentContentPreview(String documentId) async {
    final resp = await http
        .get(
          Uri.parse('$baseUrl/advocates/documents/$documentId/download'),
          headers: _headers(withJson: false),
        )
        .timeout(_reqTimeout);
    if (resp.statusCode >= 200 && resp.statusCode < 300) {
      try {
        return utf8.decode(resp.bodyBytes);
      } catch (_) {
        return 'Binary document (${resp.bodyBytes.length} bytes) verified in DBES demo vault.';
      }
    }
    throw ApiException(resp.statusCode, 'Unable to load paper (${resp.statusCode})');
  }

  Future<List<dynamic>> getMyNominations() async {
    final resp = await http.get(Uri.parse('$baseUrl/nominations/'), headers: _headers()).timeout(_reqTimeout);
    return await _handleResponse(resp) as List<dynamic>;
  }

  Future<Map<String, dynamic>> submitNomination(Map<String, dynamic> body) async {
    final resp = await http
        .post(
          Uri.parse('$baseUrl/nominations/'),
          headers: _headers(),
          body: jsonEncode(body),
        )
        .timeout(_reqTimeout);
    return await _handleResponse(resp) as Map<String, dynamic>;
  }

  Future<Map<String, dynamic>> getSevenSeatSimulation() async {
    final resp = await http
        .get(Uri.parse('$baseUrl/simulations/7-seats'), headers: _headers(withJson: false))
        .timeout(_reqTimeout);
    return await _handleResponse(resp) as Map<String, dynamic>;
  }

  Future<Map<String, dynamic>> runInteractiveSimulation(Map<String, dynamic> body) async {
    final resp = await http
        .post(
          Uri.parse('$baseUrl/simulations/7-seats/interactive'),
          headers: _headers(),
          body: jsonEncode(body),
        )
        .timeout(_reqTimeout);
    return await _handleResponse(resp) as Map<String, dynamic>;
  }
}
