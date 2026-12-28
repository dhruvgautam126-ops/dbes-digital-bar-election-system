# Digital Bar Election System (DBES)

[![FastAPI Backend](https://img.shields.io/badge/Backend-FastAPI%20%7C%20PostgreSQL%2017-0F2942)](#technology-stack)
[![Next.js Portals](https://img.shields.io/badge/Web%20Portals-Next.js%2016%20%7C%20TypeScript-1E3A5F)](#four-integrated-applications)
[![Flutter Voter](https://img.shields.io/badge/Mobile-Flutter%20Android%20APK%20%2B%20Web-047857)](#android-apk--wi-fi-lan-multi-device-testing)
[![Bilingual](https://img.shields.io/badge/Languages-English%20%7C%20%E0%A4%B9%E0%A4%BF%E0%A4%A8%E0%A5%8D%E0%A4%A6%E0%A5%80-D97706)](#four-integrated-applications)

> [!IMPORTANT]
> **EXPERIMENTAL DEMONSTRATION & INSTITUTIONAL SOFTWARE PROPOSAL ONLY**
> This repository contains fictional demonstration records and simulated election-administration workflows. It **does NOT** implement live ballot casting, online voting, real Bar Council databases, SMS/Gmail gateways, or legally binding election results. Real institutional deployment requires formal authorization from the competent election authority, legal review of applicable election rules, independent cybersecurity/privacy assessments (STQC/CERT-In VAPT & DPIA), and approved government-controlled hosting (NIC / MeghRaj).

---

## Overview

The **Digital Bar Election System (DBES)** is a unified, bilingual (**English / हिन्दी**) election administration, advocate verification, scrutiny, oversight, and public transparency platform designed for two strictly isolated jurisdictions in Uttar Pradesh, India:

1. **Ghaziabad Bar Association (`GBA`)** — District Bar Association ruleset & roster
2. **Bar Council of Uttar Pradesh (`BCUP`)** — State Bar Council ruleset & roster

DBES deliberately separates **election administration** from **ballot casting**. All four applications share a single FastAPI + PostgreSQL 17 backend with live background synchronization (`12s` auto-sync + manual **Live Sync** controls) so advocate registrations, profile updates, uploaded fictional papers, human scrutiny determinations, official notices, complaints, and certified demo result updates propagate consistently across every open portal and Android device.

---

## Four Integrated Applications

| # | Application | Directory | Technology | Scope / Port | Primary Purpose |
| --- | --- | --- | --- | --- | --- |
| **1** | **DBES Voter** | `apps/voter-mobile` | Flutter / Dart (Android APK, iOS, Web/PWA, Windows, Linux, macOS) | `:3004` + APK + Desktop | Advocate registration, profile & contact editing, **simulated local Phone/Gmail/CoP/Enrollment OTP sign-in**, fictional Paper Vault viewer, 6-state status badges, candidate nomination filing, notices/calendar/candidates, confidential complaints & appeals, notification centre, EN/HI switch, high-contrast & font-scale accessibility, TOTP MFA & password security, editable Server URL |
| **2** | **DBES Public** | `apps/public-portal` | Next.js 16 / React 19 / Tailwind CSS | `:3001` (LAN + Desktop) | Public transparency portal: bilingual election schedules, searchable candidate directory, ruleset-gated authorized voter roll (`GBA` masked extract vs `BCUP` restricted aggregate count), aggregate turnout demo, certified result showcase, official downloadable notices |
| **3** | **DBES Scrutiny** | `apps/scrutiny-portal` | Next.js 16 / React 19 / Tailwind CSS | `127.0.0.1:3002` (**Desktop Only**) | MFA-restricted scrutiny workbench: enrollment lookup, advisory discrepancy checks (`can_auto_reject = false`), document SHA-256 verification, human eligibility decisions with mandatory reason, nomination acceptance/rejection, objection & appeal review preserving prior snapshots, CSV/PDF reports |
| **4** | **DBES Audit & Admin** | `apps/admin-portal` | Next.js 16 / React 19 / Tailwind CSS | `127.0.0.1:3003` (**Desktop Only**) | MFA-restricted oversight console: PostgreSQL health & backup status, jurisdiction-scoped RBAC & officer management, election/notice administration, confidential complaint oversight, **dual-officer correction requests** (separation of duties), reconciliation & result certification workflow, tamper-evident **SHA-256 hash-chained audit log verifier**, CSV/PDF audit exports |

### Six Mandatory Advocate Status Labels (EN / HI)
- **Submitted** (`प्रस्तुत`)
- **Under Review** (`समीक्षाधीन`)
- **Verified** (`सत्यापित`)
- **Rejected** (`अस्वीकृत`)
- **Additional Information Required** (`अतिरिक्त जानकारी आवश्यक`)
- **Appeal Pending** (`अपील लंबित`)

---

## Video Tutorials & Walkthroughs (Narrated MP4)

Six `1280×720` H.264 + AAC `.mp4` walkthrough videos with spoken English explanation cover every DBES portal, workflow, and approval readiness check:

| # | Video | Duration | Contents | Availability |
| :-: | :--- | :---: | :--- | :--- |
| **00** | `00_DBES_Complete_Explanation_Master.mp4` | `4:01` | Complete combined executive presentation across all 5 videos | Local Desktop `DBES Tutorial Videos\` *(private — includes Videos 01–03)* |
| **01** | `01_Public_Portal_Real_3430_Profiles.mp4` | `0:55` | Public Home, Schedule, block filters, Member Profile modal with photo & source PDF page, 7-seat sim, notices, Hindi/English & Dark Mode | Local Desktop `DBES Tutorial Videos\` *(private — shows real member names & photos)* |
| **02** | `02_Scrutiny_Portal_Verify_And_Add_Profiles.mp4` | `0:50` | MFA officer login, KPI dashboard, full restricted dossier (photo/address/mobile), human-only verification, nominations, objections, appeals & reports | Local Desktop `DBES Tutorial Videos\` *(private — shows restricted officer dossier)* |
| **03** | `03_Audit_Admin_Portal_Votes_And_Security.mp4` | `0:58` | MFA admin login, health & SHA-256 backups, elections & notices, RBAC, dual-control corrections, certification, 7-seat × 28K sim & audit chain verifier | Local Desktop `DBES Tutorial Videos\` *(private — shows member names in RBAC table)* |
| **04** | [04_Voter_Portal_Register_Check_Profile_And_Sim.mp4](videos/04_Voter_Portal_Register_Check_Profile_And_Sim.mp4) | `0:41` | Flutter Voter App across Web/PWA, Windows `.exe`, Android APK, macOS, Linux & iOS: Password Login, OTP, **New Register**, server URL & 5 tabs | **Public — [Play / Download MP4](videos/04_Voter_Portal_Register_Check_Profile_And_Sim.mp4)** |
| **05** | [05_Committee_Approval_Overview_And_API.mp4](videos/05_Committee_Approval_Overview_And_API.mp4) | `0:34` | Real-life feasibility briefing, FastAPI OpenAPI Docs (84+ endpoints), `HTTP 404` live-voting guard & Go-Live approval checklist | **Public — [Play / Download MP4](videos/05_Committee_Approval_Overview_And_API.mp4)** |

> [!NOTE]
> **Privacy Protection:** Because this GitHub repository is public, Videos `00`, `01`, `02`, and `03` (which show local imported member records) are stored strictly in the presenter's private Desktop folder (`DBES Tutorial Videos\`) and are intentionally excluded from Git. Only the two zero-PII videos (`04` and `05`) are hosted here.

---

## Visual Walkthrough (Verified Demonstration Screenshots)

| DBES Public (EN) | DBES Public (HI) | DBES Scrutiny Workbench | DBES Admin & Audit Chain | DBES Voter (Mobile) |
| --- | --- | --- | --- | --- |
| ![Public Home EN](screenshots/01_public_home_en.png) | ![Public Home HI](screenshots/02_public_home_hi.png) | ![Scrutiny Review](screenshots/08_scrutiny_advocate_review.png) | ![Admin Audit Chain](screenshots/12_admin_audit_chain.png) | ![Voter Profile Mobile](screenshots/14_voter_profile_mobile.png) |

---

## Technology Stack

- **Backend**: Python 3.12+ (verified on Python 3.14.8), FastAPI, Pydantic v2, SQLAlchemy 2, Alembic, PostgreSQL 17, Argon2id (`argon2-cffi`), JWT + stateful `user_sessions`, TOTP MFA (`PyOTP`), ReportLab (PDF exports), Pytest.
- **Database**: PostgreSQL 17 (`29` normalized tables with UUID PKs, check/unique constraints, `BEFORE UPDATE OR DELETE` trigger `trg_audit_events_immutable` on `audit_events`).
- **Web Portals & Design System**: Monorepo npm workspaces (`@dbes/ui-design-system`, `public-portal`, `scrutiny-portal`, `admin-portal`) on Next.js 16, TypeScript, React 19, Tailwind CSS v4.
- **Mobile & Web Voter App**: Flutter 3.50.3 / Dart (`apps/voter-mobile`) building both Web (`build/web`) and universal multi-ABI release Android APKs (`arm64-v8a`, `armeabi-v7a`, `x86_64`, `minSdkVersion: 24`).

---

## Quick Start (Windows PowerShell / Command Prompt)

### 1. Localhost Startup (Single Machine)
```powershell
cd D:\DBES
# Initialize .env and start PostgreSQL + all 4 DBES apps on 127.0.0.1
D:\DBES\.venv\Scripts\python.exe scripts\dbes_ctl.py setup-env
D:\DBES\.venv\Scripts\python.exe scripts\dbes_ctl.py start-all
D:\DBES\.venv\Scripts\python.exe scripts\dbes_ctl.py status
```

First-time database migration & fictional seed (already executed in preconfigured runtime):
```powershell
cd D:\DBES\backend
D:\DBES\.venv\Scripts\alembic.exe upgrade head
D:\DBES\.venv\Scripts\python.exe -m app.seed
```

> Demo passwords & TOTP secrets are generated locally into `D:\DBES\.runtime\LOCAL_DEMO_CREDENTIALS.txt` (gitignored and never committed).

### 2. Multi-Platform DBES Voter (Mobile APK, Web/PWA & Desktop) + Desktop-Isolated Admin/Scrutiny
Run your desktop host so **Scrutiny (`127.0.0.1:3002`)** and **Audit & Admin (`127.0.0.1:3003`)** stay strictly restricted to Desktop loopback (`127.0.0.1`), while **DBES Voter** runs across Mobile Android APKs, Web/PWA browsers (`:3004`), and Desktop apps (`launch_voter_desktop.bat` / native CI `.exe` & Linux builds):

```powershell
cd D:\DBES
# Start PostgreSQL (127.0.0.1) + Scrutiny/Admin (127.0.0.1 Desktop-Only) + API/Public/Voter (0.0.0.0)
D:\DBES\.venv\Scripts\python.exe scripts\dbes_ctl.py start-lan

# Launch DBES Voter in standalone Chrome/Edge Desktop App mode on Windows
scripts\launch_voter_desktop.bat

# Build universal release Android APK pointing to detected Desktop Wi-Fi IP
D:\DBES\.venv\Scripts\python.exe scripts\dbes_ctl.py build-apk
# Output: D:\DBES\releases\dbes-voter-demo.apk (+ .sha256 checksum)
```

> [!NOTE]
> - **In-App Server Override**: In DBES Voter, you can change and verify **Laptop Backend Server URL** (`http://<YOUR_LAN_IP>:8000/api/v1` on mobile, `http://127.0.0.1:8000/api/v1` on desktop) directly on the sign-in or settings screen without rebuilding.
> - **Windows Firewall**: If a phone on the same Wi-Fi cannot connect to `http://<LAN_IP>:8000`, run once in **PowerShell as Administrator**:
>   `New-NetFirewallRule -DisplayName "DBES LAN Demo" -Direction Inbound -Protocol TCP -LocalPort 8000,3001,3004 -Action Allow`
> - **Multi-Platform Downloads**: GitHub Actions (`.github/workflows/ci.yml`) automatically builds and uploads **Android APK (`dbes-voter-demo-apk`)**, **Web/PWA bundle (`dbes-voter-web-pwa`)**, **Windows Desktop `.exe` (`dbes-voter-windows-desktop`)**, **Linux Desktop (`dbes-voter-linux-desktop`)**, **macOS Desktop (`dbes-voter-macos-desktop`)**, and **unsigned iOS IPA (`dbes-voter-ios-unsigned`)** on every push to `main`.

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
├── .github/workflows/ci.yml         # Backend, Web, and Flutter Android APK CI pipeline
├── apps/
│   ├── public-portal/               # Next.js DBES Public Portal (:3001)
│   ├── scrutiny-portal/             # Next.js DBES Scrutiny Portal (:3002)
│   ├── admin-portal/                # Next.js DBES Audit & Admin Portal (:3003)
│   └── voter-mobile/                # Flutter DBES Voter Android / iOS / Web (:3004)
├── backend/
│   ├── app/                         # Modular FastAPI modules (auth, advocates, eligibility, etc.)
│   ├── migrations/                  # Alembic migrations + DB immutability trigger
│   └── tests/                       # Unit, security, isolation, governance, 4-app sync tests
├── packages/ui-design-system/       # Shared DBES brand tokens, i18n, LAN-aware API client, PortalShell
├── releases/                        # SHA-256 metadata for built Android APKs (binaries gitignored)
├── scripts/dbes_ctl.py              # Local & Wi-Fi LAN lifecycle controller + APK builder + DB backup/restore
├── screenshots/                     # Verified demonstration UI captures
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
