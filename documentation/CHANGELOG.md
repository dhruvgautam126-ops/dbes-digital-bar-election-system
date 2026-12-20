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
  - Complete technical architecture, DB ER design, API reference, security & privacy plans, government hosting architecture, manuals (User, Scrutiny, Admin), testing strategy, roadmap, known limitations, 25 passing automated tests (18 Pytest, 5 Web, 2 Flutter), PostgreSQL backup/restore verification, and verified E2E screenshots.
- **Simulated OTP Vault, Live 4-App Sync, Wi-Fi LAN Mode & Release Android APK**:
  - Added simulated local Phone/Gmail/CoP/Enrollment-Ref 6-digit OTP verification (`/api/v1/auth/otp/request`, `/otp/verify`) with normalized `+91`/10-digit phone masking, profile/contact editor, and in-app fictional Paper Vault preview (`/advocates/documents/{id}/download`).
  - Added 12-second live background synchronization and header `Live Sync` controls across `Public`, `Scrutiny`, `Admin` (`PortalShell`), and `DBES Voter` (`Timer.periodic`), plus linked Email & masked Mobile display in Scrutiny Officer review, dynamic `getApiBaseUrl()` on LAN report downloads, and 360px Android mobile dropdown/layout fixes.
  - Added Wi-Fi LAN binding (`scripts/dbes_ctl.py start-lan`), RFC-1918 CORS regex in FastAPI dev mode, editable Server URL sync card & candidate nomination filing in DBES Voter, `icon.svg` app icons across all 4 apps, universal multi-ABI release Android APK build pipeline (`dbes_ctl.py build-apk` + `.github/workflows/ci.yml`), refreshed `README.md`, `TEST_AND_VERIFICATION_REPORT.md`, and `test_four_app_simultaneous_sync.py` (26 passing automated checks total).
- **Multi-Platform DBES Voter Expansion & Desktop-Only Admin/Scrutiny Isolation**:
  - Scaffolded native `windows/`, `linux/`, and `macos/` Flutter desktop projects (`DBES Voter (Demo)` window titles + custom icons), added responsive `NavigationRail` desktop layout (`>=760px`), installable Web/PWA (`manifest.json` + PNG icons), standalone desktop launcher (`scripts/launch_voter_desktop.bat`), and multi-platform CI jobs (`flutter-voter`, `flutter-voter-windows`, `flutter-voter-linux` producing Android APK, Web/PWA, Windows `.exe`, and Linux builds; 27 passing automated checks total).
  - Locked `DBES Scrutiny (127.0.0.1:3002)` and `DBES Audit & Admin (127.0.0.1:3003)` strictly to Desktop loopback in `scripts/dbes_ctl.py start-lan` while keeping DBES Voter (`APK`, `Web/PWA :3004`, `Desktop`) and Public (`:3001`) network-accessible.
- **7-Seat x 4-Candidate x 28,000-Voter Simulation & Isolated Load Benchmark (`GBA-SIM-7SEATS-2026`)**:
  - Added Alembic migration `795e8ae14f9b`, `backend/app/simulations/` module (`SimulationScenario`, `SimulationInteractiveEvent`, `/api/v1/simulations/7-seats`, `/interactive`, `/benchmark-sync`), and seeded 7 independent Bar seats (`SEAT-1`..`SEAT-7`) with 4 approved candidates per seat (`28` total) and linked draft `TallyRun`.
  - Built shared `<SevenSeatSimulationBoard />` in `@dbes/ui-design-system` rendered across `DBES Public` (`7-Seat Simulation`), `DBES Audit & Admin` (interactive sandbox + cohort controls), and `DBES Voter` (5th `7-Seat Sim` tab with non-binding interactive selection).
  - Created `scripts/run_28k_simulation_benchmark.py` and `scripts/sim_bench_worker.py` targeting isolated PostgreSQL database `dbes_sim_bench` (`28,000` voters = `4,000/seat`, enforcing `UNIQUE(seat_code, voter_ref)` and rejecting `350/350` duplicate collisions via `HTTP 409`), writing verified telemetry to `documentation/SIMULATION_28K_BENCHMARK_REPORT.md`.
