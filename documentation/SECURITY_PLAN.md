# DBES Security Plan

> [!NOTE]
> Security controls in DBES are designed into the platform architecture from Phase 1 onward. This document covers local demonstration controls as well as mandatory hardening prerequisites before any institutional/government hosting review.

## 1. Threat Model & Key Assets

- **Restricted Advocate PII & Documents**: Enrollment references, simulated document files, profile metadata.
- **Scrutiny & Grievance Confidentiality**: Internal officer review notes, discrepancy flags, confidential complaints (`complaints.is_confidential`), appellate deliberations.
- **Jurisdiction Isolation Boundaries**: Complete administrative separation between **Ghaziabad Bar Association (GBA)** and **Bar Council of Uttar Pradesh (BCUP)**.
- **Audit & Result Integrity**: Preventing silent alteration of historical verification decisions, audit events, correction records, or certified demonstration results.

## 2. Implemented Security Controls (20 Controls Checklist)

| # | Control | Implementation in DBES |
| --- | --- | --- |
| 1 | Role-Based Access Control (RBAC) | `roles`, `permissions`, `role_permissions`, `user_role_assignments`, server-side dependency guards |
| 2 | Least-Privilege Access | Separate roles: `advocate`, `scrutiny_officer`, `chief_scrutiny_officer`, `election_admin`, `auditor`, `super_admin` |
| 3 | Strong Password Hashing | Argon2id (`argon2-cffi` default high-cost parameters) with per-user salts |
| 4 | Secure Session Handling | Short-lived signed JWT access tokens + database-backed `user_sessions` supporting instant revocation & expiry |
| 5 | Multi-Factor Authentication (MFA) | TOTP (`PyOTP` RFC 6238) architecture for restricted officer/admin accounts (`mfa_verified` claim enforced on restricted portals) |
| 6 | Input Validation | Strict Pydantic v2 schemas (length bounds, enums, regex formats for enrollment IDs, sanitized strings) |
| 7 | SQL Injection Protection | 100% parameterized SQLAlchemy 2 ORM/Core queries; zero raw string SQL interpolation |
| 8 | Cross-Site Scripting (XSS) Protection | React/Next.js auto-escaping, strict `Content-Security-Policy`, server-side input sanitization, no `dangerouslySetInnerHTML` |
| 9 | CSRF Protection | Bearer token auth header isolation + strict CORS allowlist + `SameSite` cookie guidance for gateway deployments |
| 10 | Rate Limiting | Sliding-window in-memory / Redis-ready middleware (`DBES_RATE_LIMIT_PER_MINUTE`) returning HTTP 429 & logging `security_events` |
| 11 | Login Throttling | Account lockout after `DBES_LOGIN_MAX_ATTEMPTS` (default 5) failed logins for `DBES_LOGIN_LOCKOUT_MINUTES` (default 15) + `security_events` telemetry |
| 12 | Secure HTTP Headers | Middleware injecting `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`, `Permissions-Policy`, `Cache-Control: no-store` on restricted routes |
| 13 | Encryption in Transit | TLS 1.3 / HTTPS mandated at reverse proxy (NIC/MeghRaj ingress); local HTTP restricted to `127.0.0.1` loopback |
| 14 | Encryption at Rest Design | PostgreSQL TDE / encrypted volumes + encrypted storage for sensitive columns (`mfa_secret_encrypted`) and backup checksums |
| 15 | Secret Management | All secrets loaded via `.env` / environment variables; `.env` excluded in `.gitignore`; `.env.example` contains placeholders only |
| 16 | Audit-Event Integrity | SHA-256 hash chain (`prev_hash` -> `event_hash`) + PostgreSQL `BEFORE UPDATE OR DELETE` trigger forbidding mutation |
| 17 | Backup & Recovery | Timestamped `pg_dump` script (`scripts/backup-db.ps1`) + SHA-256 verification + `backup_records` table |
| 18 | Security Monitoring | Dedicated `security_events` log and Admin Security Monitor UI for lockouts, MFA failures, cross-jurisdiction denials |
| 19 | Dependency Vulnerability Checks | Pinned `requirements.txt` & `package-lock.json`, CI audit hooks (`pip-audit` / `npm audit` advisory checks) |
| 20 | Access Revocation & Incident Response | One-click officer role/session revocation in Admin portal; documented incident containment & key rotation runbook below |

## 3. Jurisdiction Isolation Enforcement

Every restricted query and mutation resolves the active actor's `user_role_assignments` for the target `jurisdiction_id`. Cross-jurisdiction attempts (e.g., a `GBA` officer requesting a `BCUP` advocate or nomination) are denied with **HTTP 403 Forbidden** and automatically recorded as a `cross_jurisdiction_denied` high-severity entry in `security_events`.

## 4. Incident Response Runbook (Summary)

1. **Detection**: Monitor `security_events` (`account_locked`, `cross_jurisdiction_denied`, `mfa_failed`, audit chain verification mismatch).
2. **Containment**: Revoke active sessions via `/api/v1/admin/users/{id}/revoke-sessions`, deactivate compromised officer assignment, rotate `DBES_JWT_SECRET_KEY`.
3. **Eradication & Recovery**: Verify `audit_events` cryptographic chain via `/api/v1/audit/verify-chain`, restore verified PostgreSQL backup if needed, review `correction_requests`.
4. **Post-Incident Reporting**: Align reporting timelines with applicable **CERT-In** Directions (e.g., 6-hour incident notification obligation for qualifying entities once formally deployed). **No claim of formal CERT-In compliance is made for this development prototype.**
