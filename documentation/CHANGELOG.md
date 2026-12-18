# Changelog — Digital Bar Election System (DBES)

## [0.1.0-demo] — 2026-12-18

### Added
- **Monorepo & Runtime Infrastructure (`D:\DBES`)**:
  - Initialized Git repository, `.gitignore`, `.env.example`, `docker-compose.yml`, `.github/workflows/ci.yml`, and `scripts/dbes_ctl.py` local Windows runtime controller.
  - Configured portable PostgreSQL 17.12 (`127.0.0.1:55432`), Python `.venv`, npm workspaces, and Flutter 3.50.3 SDK inside gitignored `.runtime/`.
- **PostgreSQL Database & Alembic Schema (`29 Tables`)**:
  - Full normalized UUID schema across auth, RBAC, jurisdictions (`GBA` & `BCUP`), rulesets, advocates, demo documents, elections, electoral rolls, eligibility reviews, candidates, nominations, scrutiny reviews, objections, appeals, confidential complaints, notifications, append-only SHA-256 hash-chained `audit_events`, dual-control `correction_requests`, fictional `tally_runs`, `certified_results`, `system_settings`, `security_events`, `public_notices`, and `backup_records`.
  - PostgreSQL `BEFORE UPDATE OR DELETE` trigger (`trg_audit_events_immutable`) preventing audit mutation at DB engine layer.
- **FastAPI Backend (`/api/v1`)**:
  - Argon2id password hashing, JWT + stateful `user_sessions`, TOTP MFA (`PyOTP`), login throttling/lockout, sliding-window rate limiter, HTTP security headers, live-voting route prohibition (`404`), and strict backend jurisdiction isolation (`GBA` vs `BCUP`).
  - Advisory discrepancy check engine (`can_auto_reject = false`), human-only eligibility decisions, non-destructive dual-officer corrections, appeal snapshots, CSV & PDF report exports (`ReportLab`), and unauthenticated privacy-filtered `/api/v1/public/*` facade.
  - Idempotent demo dataset seeder (`app/seed.py`) generating dynamic local credentials into `.runtime/LOCAL_DEMO_CREDENTIALS.txt`.
- **Shared Institutional Design System (`@dbes/ui-design-system`) & Three Next.js Portals**:
  - **DBES Public (`:3001`)**: Bilingual EN/HI portal, schedules, searchable candidate directory, ruleset-governed authorized voter roll (`GBA` masked extract vs `BCUP` restricted counts), aggregate turnout demo, certified result showcase, downloads.
  - **DBES Scrutiny (`:3002`)**: MFA-gated officer workbench with enrollment quick match, advisory discrepancy alerts, document review, human eligibility determination, nominations, objections, appeals with preserved prior snapshots, CSV/PDF exports.
  - **DBES Audit & Administration (`:3003`)**: MFA-gated health/backup monitor, election & notice publishing, RBAC/officer roster, confidential complaint oversight, dual-control corrections, result certification workflow, SHA-256 audit chain verifier, security event feed, CSV/PDF audit exports.
- **DBES Voter Mobile/Web App (`apps/voter-mobile` — Flutter/Dart)**:
  - Cross-platform Android/iOS/Web app (`:3004`) with registration, profile editing, fictional document upload, 6-state status badges, notices/calendar/candidates, confidential complaints & appeals, notification centre, EN/HI switcher, high-contrast & text-scaling accessibility controls, password/MFA settings.
- **Documentation & Verification**:
  - Complete technical architecture, DB ER design, API reference, security & privacy plans, government hosting architecture, manuals (User, Scrutiny, Admin), testing strategy, roadmap, known limitations, 24 passing automated tests, PostgreSQL backup/restore verification, and 15 Playwright E2E screenshots.
