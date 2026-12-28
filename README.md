# Digital Bar Election System (DBES)

[![FastAPI Backend](https://img.shields.io/badge/Backend-FastAPI%20%7C%20PostgreSQL%2017-0F2942)](#technology-stack)
[![Next.js Portals](https://img.shields.io/badge/Web%20Portals-Next.js%2016%20%7C%20TypeScript-1E3A5F)](#four-integrated-applications)
[![Flutter Voter](https://img.shields.io/badge/Multi--Platform-Web%20%7C%20Windows%20%7C%20Android%20%7C%20iOS%20%7C%20macOS%20%7C%20Linux-047857)](#quick-start-windows-powershell--command-prompt)
[![Bilingual](https://img.shields.io/badge/Languages-English%20%7C%20%E0%A4%B9%E0%A4%BF%E0%A4%A8%E0%A5%8D%E0%A4%A6%E0%A5%80-D97706)](#four-integrated-applications)

> [!IMPORTANT]
> **PRIVACY & SCOPE SAFEGUARD**
> All public links, screenshots, and videos inside this public repository use **fictional showcase data only** (zero real advocate personal records, photos, phone numbers, or residential addresses). Live binding ballot casting is intentionally **disabled in code (`DBES_ALLOW_LIVE_VOTING=false`, returning `HTTP 404` on voting routes)** pending formal Bar Council authorization, legal review, STQC/GIGW assessment, and independent **CERT-In empanelled VAPT** security auditing.

---

## Live Cloud Showcase URLs (Fictional Data Only)

| Portal | Live URL | Mode |
| :--- | :--- | :--- |
| **DBES Public Portal** | https://dbes-portal.vercel.app | Static Cloud Showcase (zero real PII) |
| **DBES Scrutiny Workbench** | https://dbes-scrutiny.vercel.app | Showcase Gate (Desktop-only + MFA locally) |
| **DBES Audit & Admin Console** | https://dbes-admin.vercel.app | Showcase Gate (Desktop-only + MFA locally) |
| **DBES Voter Web / App Hub** | https://dbes-voter.vercel.app | Multi-platform Showcase |
| **DBES Voter Web (GitHub Pages)** | https://dhruvgautam126-ops.github.io/dbes-digital-bar-election-system/ | Static Flutter Web/PWA |
| **FastAPI Backend Docs** | https://dbes-api.vercel.app/docs | OpenAPI Specification |

---

## Video Tutorials & Walkthroughs (All 6 Narrated MP4s)

Every video below is encoded as **H.264 + AAC `.mp4` (`1280×720`, loudness-normalized spoken English explanation)** using **zero-PII fictional showcase captures** — ready to play or download directly from GitHub:

| # | Video (Click to Play / Download) | Covers |
| :-: | :--- | :--- |
| **00** | [00_DBES_Complete_Showcase_Master.mp4](videos/00_DBES_Complete_Showcase_Master.mp4) | **Complete Master Walkthrough** combining all 5 portal videos in sequence |
| **01** | [01_Public_Portal_Showcase_Overview.mp4](videos/01_Public_Portal_Showcase_Overview.mp4) | Public Home (EN/HI), Candidate Directory, Masked Authorized Voter Roll, Results & Executive Empty States |
| **02** | [02_Scrutiny_Portal_Overview.mp4](videos/02_Scrutiny_Portal_Overview.mp4) | MFA Officer Workbench, Human-Only Verification Checklist, Documents, Objections & Preserved-Snapshot Appeals |
| **03** | [03_Audit_Admin_Portal_Overview.mp4](videos/03_Audit_Admin_Portal_Overview.mp4) | Health & SHA-256 Backups, Dual-Control Corrections & Immutable Hash-Chained Audit Log |
| **04** | [04_Voter_Portal_Register_Check_Profile_And_Sim.mp4](videos/04_Voter_Portal_Register_Check_Profile_And_Sim.mp4) | Flutter Voter App: Password Login, Phone/Email OTP, **New Register**, Server URL & 5 Authenticated Tabs |
| **05** | [05_Committee_Approval_Overview_And_API.mp4](videos/05_Committee_Approval_Overview_And_API.mp4) | Executive Approval Briefing, FastAPI OpenAPI Docs (84+ endpoints), `HTTP 404` Voting Guard & Go-Live Checklist |

> [!TIP]
> For direct embedded preview on GitHub, click any `.mp4` link above and press **View raw / Download**. The full local roll walkthrough recordings containing real Ghaziabad Bar Association PDF records remain strictly offline on the presenter's private machine.

---

## Visual Walkthrough Gallery (22 Verified Screenshots)

### 1. DBES Public Portal — Desktop, Bilingual, Cloud Showcase & Mobile

| Public Home (English) | Public Home (Hindi) | Candidate Directory |
| :---: | :---: | :---: |
| ![Public Home EN](screenshots/01_public_home_en.png) | ![Public Home HI](screenshots/02_public_home_hi.png) | ![Public Candidates](screenshots/03_public_candidates.png) |

| Authorized Voter Roll (Masked) | Results & Archive | Mobile Responsive (`390px`) |
| :---: | :---: | :---: |
| ![Public Voter Roll](screenshots/04_public_voter_roll.png) | ![Public Results](screenshots/05_public_results.png) | ![Public Mobile](screenshots/06_public_mobile_responsive.png) |

| Live Vercel Cloud Showcase | Cloud Showcase Roll | Clean Pre-Nomination State |
| :---: | :---: | :---: |
| ![Cloud Showcase](screenshots/18_public_cloud_showcase.png) | ![Cloud Roll](screenshots/21_public_cloud_roll_showcase.png) | ![Clean Empty State](screenshots/19_public_candidates_clean_empty.png) |

### 2. DBES Scrutiny Officer Workbench (Desktop-Only + TOTP MFA)

| Officer Dashboard | Advocate Dossier & Human Decision | Appeals (Preserved Snapshot) |
| :---: | :---: | :---: |
| ![Scrutiny Dashboard](screenshots/07_scrutiny_dashboard.png) | ![Scrutiny Review](screenshots/08_scrutiny_advocate_review.png) | ![Scrutiny Appeals](screenshots/09_scrutiny_appeals.png) |

### 3. DBES Audit & Administration Console (Desktop-Only + TOTP MFA)

| System Health & Backups | Dual-Control Corrections | Immutable SHA-256 Audit Chain |
| :---: | :---: | :---: |
| ![Admin Health Backups](screenshots/10_admin_health_backups.png) | ![Admin Dual Corrections](screenshots/11_admin_dual_corrections.png) | ![Admin Audit Chain](screenshots/12_admin_audit_chain.png) |

### 4. DBES Voter Application (Web, Desktop, Mobile & OTP Flow)

| Voter Sign-In (Mobile) | Advocate Profile & Docs | Elections & Notices |
| :---: | :---: | :---: |
| ![Voter Sign In](screenshots/13_voter_signin_mobile.png) | ![Voter Profile](screenshots/14_voter_profile_mobile.png) | ![Voter Elections](screenshots/15_voter_elections_mobile.png) |

| Phone / Email OTP Screen | Generated OTP Verification | Polished Desktop Web View |
| :---: | :---: | :---: |
| ![Voter OTP](screenshots/16_voter_otp_screen.png) | ![Voter OTP Generated](screenshots/17_voter_otp_generated.png) | ![Voter Desktop Web](screenshots/20_voter_web_desktop_polished.png) |

### 5. Shared FastAPI Backend (84+ Documented Endpoints)

![FastAPI OpenAPI Swagger Docs](screenshots/22_api_docs_swagger.png)

---

## Four Integrated Applications

| # | Application | Directory | Technology | Scope / Port | Primary Purpose |
| --- | --- | --- | --- | --- | :--- |
| **1** | **DBES Voter** | `apps/voter-mobile` | Flutter / Dart (Android APK, iOS, Web/PWA, Windows, Linux, macOS) | `:3004` + APK + Desktop | Advocate registration, profile & contact editing, OTP sign-in flow, Paper Vault viewer, 6-state status badges, candidate nomination filing, notices/calendar/candidates, confidential complaints & appeals, notification centre, EN/HI switch, high-contrast & font-scale accessibility, TOTP MFA & password security, editable Server URL |
| **2** | **DBES Public** | `apps/public-portal` | Next.js 16 / React 19 / Tailwind CSS | `:3001` (LAN + Desktop) | Public transparency portal: bilingual election schedules, searchable candidate directory, ruleset-gated authorized voter roll (`GBA` masked extract + block filters & profile modal vs `BCUP` aggregate count), 7-seat × 28K load board, certified result showcase, official downloadable notices |
| **3** | **DBES Scrutiny** | `apps/scrutiny-portal` | Next.js 16 / React 19 / Tailwind CSS | `127.0.0.1:3002` (**Desktop Only**) | MFA-restricted scrutiny workbench: enrollment lookup, block filtering, advisory discrepancy checks (`can_auto_reject = false`), document SHA-256 verification, human eligibility decisions with mandatory reason, nomination acceptance/rejection, objection & appeal review preserving prior snapshots, CSV/PDF reports |
| **4** | **DBES Audit & Admin** | `apps/admin-portal` | Next.js 16 / React 19 / Tailwind CSS | `127.0.0.1:3003` (**Desktop Only**) | MFA-restricted oversight console: PostgreSQL health & backup status, jurisdiction-scoped RBAC & officer management, election/notice administration, confidential complaint oversight, **dual-officer correction requests** (separation of duties), reconciliation & 3-step result certification workflow, tamper-evident **SHA-256 hash-chained audit log verifier**, interactive 7-seat simulation, CSV/PDF audit exports |

### Six Mandatory Advocate Status Labels (EN / HI)
- **Submitted** (`प्रस्तुत`)
- **Under Review** (`समीक्षाधीन`)
- **Verified** (`सत्यापित`)
- **Rejected** (`अस्वीकृत`)
- **Additional Information Required** (`अतिरिक्त जानकारी आवश्यक`)
- **Appeal Pending** (`अपील लंबित`)

---

## Technology Stack

- **Backend**: Python 3.12+ (verified on Python 3.14.8), FastAPI, Pydantic v2, SQLAlchemy 2, Alembic, PostgreSQL 17, Argon2id (`argon2-cffi`), JWT + stateful `user_sessions`, TOTP MFA (`PyOTP`), ReportLab (PDF exports), Pytest.
- **Database**: PostgreSQL 17 (`29` normalized core tables + optional local-only `member_profiles` table for offline PDF imports; `BEFORE UPDATE OR DELETE` trigger `trg_audit_events_immutable` on `audit_events`).
- **Web Portals & Design System**: Monorepo npm workspaces (`@dbes/ui-design-system`, `public-portal`, `scrutiny-portal`, `admin-portal`) on Next.js 16, TypeScript, React 19, Tailwind CSS v4.
- **Mobile & Desktop Voter App**: Flutter 3.50.3 / Dart (`apps/voter-mobile`) building Web/PWA, Android APK (`arm64-v8a`, `armeabi-v7a`, `x86_64`), Windows `.exe`, Linux, macOS, and unsigned iOS IPA.

---

## Quick Start (Windows PowerShell / Command Prompt)

### 1. Localhost Startup (Single Machine)
```powershell
cd D:\DBES
D:\DBES\.venv\Scripts\python.exe scripts\dbes_ctl.py setup-env
D:\DBES\.venv\Scripts\python.exe scripts\dbes_ctl.py start-all
D:\DBES\.venv\Scripts\python.exe scripts\dbes_ctl.py status
```

First-time database migration & fictional seed:
```powershell
cd D:\DBES\backend
D:\DBES\.venv\Scripts\alembic.exe upgrade head
D:\DBES\.venv\Scripts\python.exe -m app.seed
```

> Local credentials & TOTP secrets are generated locally into `D:\DBES\.runtime\LOCAL_DEMO_CREDENTIALS.txt` (gitignored and never committed).

### 2. Multi-Platform DBES Voter (Mobile APK, Web/PWA & Desktop) + Desktop-Isolated Admin/Scrutiny
```powershell
cd D:\DBES
# Start PostgreSQL (127.0.0.1) + Scrutiny/Admin (127.0.0.1 Desktop-Only) + API/Public/Voter (0.0.0.0)
D:\DBES\.venv\Scripts\python.exe scripts\dbes_ctl.py start-lan

# Launch DBES Voter in standalone Chrome/Edge Desktop App mode on Windows
scripts\launch_voter_desktop.bat

# Build universal release Android APK pointing to detected Desktop Wi-Fi IP
D:\DBES\.venv\Scripts\python.exe scripts\dbes_ctl.py build-apk
```

---

## Security & Governance Architecture

- **Backend Jurisdiction Isolation**: Every protected route enforces `enforce_jurisdiction_permission(...)`; a `GBA` officer receives `403 Forbidden` when requesting `BCUP` records and vice versa.
- **No Auto-Rejection / Human-in-the-Loop**: `compute_advisory_flags()` attaches non-binding hints (`can_auto_reject = false`); final eligibility & nomination outcomes require an authenticated officer, documented reason, and audit trail.
- **Immutable Audit Chain & Dual Control**: `audit_events` maintains a SHA-256 hash chain enforced by PostgreSQL `BEFORE UPDATE OR DELETE` trigger. Correction requests enforce separation of duties (`requesting_officer != approving_officer`) and preserve `previous_value`.
- **Public Privacy Facade**: `/api/v1/public/*` never exposes emails, mobile numbers, private documents, internal scrutiny notes, or confidential complaints.
- **Live Voting Strictly Disabled**: `DBES_ALLOW_LIVE_VOTING=false` and scope-guard middleware returns `404` on `/vote`, `/ballots`, `/cast-vote`, `/live-voting`.

---

## Repository Structure

```text
DBES/
├── .github/workflows/ci.yml         # Backend, Web, and Flutter 6-platform CI pipeline
├── apps/
│   ├── public-portal/               # Next.js DBES Public Portal (:3001)
│   ├── scrutiny-portal/             # Next.js DBES Scrutiny Portal (:3002)
│   ├── admin-portal/                # Next.js DBES Audit & Admin Portal (:3003)
│   └── voter-mobile/                # Flutter DBES Voter Android / iOS / Web / Desktop (:3004)
├── backend/
│   ├── app/                         # Modular FastAPI modules (auth, advocates, eligibility, etc.)
│   ├── migrations/                  # Alembic migrations + DB immutability trigger
│   └── tests/                       # Unit, security, isolation, governance, 4-app sync tests
├── packages/ui-design-system/       # Shared DBES brand tokens, i18n, LAN-aware API client, PortalShell
├── releases/                        # SHA-256 metadata for built Android APKs (binaries gitignored)
├── scripts/dbes_ctl.py              # Local & Wi-Fi LAN lifecycle controller + APK builder + DB backup/restore
├── screenshots/                     # 22 verified zero-PII showcase UI captures
├── videos/                          # 6 zero-PII narrated H.264 + AAC MP4 walkthrough videos
└── documentation/                   # Full technical specs, manuals, ER diagrams & test reports
```

---

## Documentation Index

- [Test & Verification Report](documentation/TEST_AND_VERIFICATION_REPORT.md)
- [7-Seat x 28K Simulation & Load Benchmark Report](documentation/SIMULATION_28K_BENCHMARK_REPORT.md)
- [Project Status Report](documentation/PROJECT_STATUS.md)
- [Project Overview](documentation/PROJECT_OVERVIEW.md)
- [Project Architecture & Diagrams](documentation/PROJECT_ARCHITECTURE.md) | [Mermaid Diagrams](documentation/diagrams/SYSTEM_ARCHITECTURE.md)
- [Database Design & ER Schema](documentation/DATABASE_DESIGN.md)
- [API Documentation](documentation/API_DOCUMENTATION.md)
- [Security Plan](documentation/SECURITY_PLAN.md)
- [Privacy Plan](documentation/PRIVACY_PLAN.md)
- [User Manual (Voter & Public)](documentation/USER_MANUAL.md)
- [Scrutiny Officer Manual](documentation/SCRUTINY_MANUAL.md)
- [Administrator & Audit Manual](documentation/ADMIN_MANUAL.md)
- [Government Hosting Deployment Architecture](documentation/DEPLOYMENT_ARCHITECTURE.md)
- [Testing Strategy](documentation/TESTING_STRATEGY.md)
- [Development Roadmap](documentation/DEVELOPMENT_ROADMAP.md)
- [Known Limitations & Legal Boundaries](documentation/KNOWN_LIMITATIONS.md)
- [Changelog](documentation/CHANGELOG.md)
