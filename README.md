# Digital Bar Election System (DBES)

> [!IMPORTANT]
> **EXPERIMENTAL DEMONSTRATION & INSTITUTIONAL PROPOSAL ONLY**
> This repository contains fictional demonstration data and simulated election administration workflows. It **does NOT** implement live ballot casting, online voting, or legally binding election results. Real deployment requires formal approval from the competent bar/election authority, legal review of applicable rules, independent cybersecurity & privacy assessments, and approved government-controlled hosting.

## Overview

The **Digital Bar Election System (DBES)** is a unified, bilingual (**English / हिन्दी**) digital election administration and public transparency platform designed for two distinct, strictly isolated bar jurisdictions in Uttar Pradesh, India:

1. **Ghaziabad Bar Association (GBA)** — District Bar Association jurisdiction
2. **Bar Council of Uttar Pradesh (BCUP)** — State Bar Council jurisdiction

DBES separates **election administration** from **ballot casting** and models the complete pre-poll, scrutiny, grievance, and post-poll reconciliation/certification governance workflow with strict human-in-the-loop accountability, separation of duties, and tamper-evident audit logging.

## Four Integrated Applications

| Application | Stack | Local Port | Target Users | Core Purpose |
| --- | --- | --- | --- | --- |
| **1. DBES Voter** (`apps/voter-mobile`) | Flutter / Dart (Android, iOS, Web) | `3004` (Web demo) | Advocates (Fictional demo profiles) | Registration, profile & enrollment view, fictional document upload, verification & eligibility tracking, notices, calendar, candidates, complaints, appeals, notifications, EN/HI, accessibility |
| **2. DBES Public** (`apps/public-portal`) | Next.js / TypeScript / Tailwind | `3001` | Public, Advocates, Media | Bilingual notices, schedules, candidate directory & profiles, privacy-filtered authorized voter roll, aggregate turnout demo, certified result publication workflow, historical archive |
| **3. DBES Scrutiny** (`apps/scrutiny-portal`) | Next.js / TypeScript / Tailwind | `3002` | Authorized Scrutiny Officers | Restricted verification workspace: enrollment ref matching, document checklist, automated discrepancy/duplicate flags (never auto-rejecting!), human eligibility determinations, objections, appeals, exportable scrutiny reports |
| **4. DBES Audit & Admin** (`apps/admin-portal`) | Next.js / TypeScript / Tailwind | `3003` | Election Administrators & Auditors | Jurisdiction-scoped RBAC, election & ruleset configuration, officer management, complaint oversight, hash-chained audit log viewer, security monitoring, dual-officer correction requests, recount/reconciliation & result certification workflow |

## Technology Stack & Runtime Notes

- **Backend**: FastAPI, Pydantic v2, SQLAlchemy 2, Alembic, PostgreSQL 17, Argon2id (`argon2-cffi`), JWT + stateful session registry, TOTP MFA (`PyOTP`), Pytest.
- **Python Runtime Note**: Developed and verified on Python 3.14.8 (compatible with Python 3.12+ requirements in `pyproject.toml`; documented in `documentation/KNOWN_LIMITATIONS.md`).
- **Database**: Portable local PostgreSQL 17.12 (`D:\DBES\.runtime\pgsql`) initialized on port `55432` to run cleanly on Windows without requiring Docker or administrative service installation.
- **Web Portals**: Next.js (App Router), TypeScript, React, Tailwind CSS, shared `@dbes/ui-design-system`.
- **Mobile Application**: Flutter 3.50.3 / Dart (Android, iOS, Web target).

## Quick Start (Windows PowerShell / Command Prompt)

See [documentation/PROJECT_OVERVIEW.md](documentation/PROJECT_OVERVIEW.md) and [documentation/DEVELOPMENT_ROADMAP.md](documentation/DEVELOPMENT_ROADMAP.md) for detailed architecture and setup instructions.

```powershell
cd D:\DBES
D:\DBES\.venv\Scripts\python.exe scripts\dbes_ctl.py setup-env
# Start local portable PostgreSQL 17.12 on 127.0.0.1:55432
D:\DBES\.runtime\pgsql\bin\postgres.exe -D D:\DBES\.runtime\pgdata -p 55432 -h 127.0.0.1
```

In a new terminal window:

```powershell
cd D:\DBES\backend
D:\DBES\.venv\Scripts\alembic.exe upgrade head
D:\DBES\.venv\Scripts\python.exe -m app.seed
D:\DBES\.venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8000
```

Start the web portals & Flutter Voter web demo (or use `scripts\dbes_ctl.py` for one-command start & LAN server mode):

```powershell
cd D:\DBES
# Option A: One-command localhost startup
D:\DBES\.venv\Scripts\python.exe scripts\dbes_ctl.py start-all

# Option B: Laptop Wi-Fi LAN Server Mode (for phone APKs & LAN browsers on same Wi-Fi)
D:\DBES\.venv\Scripts\python.exe scripts\dbes_ctl.py start-lan

# Build release Android APK targeting detected Laptop LAN IP
D:\DBES\.venv\Scripts\python.exe scripts\dbes_ctl.py build-apk
```

Manual localhost commands:

```powershell
cd D:\DBES
npm.cmd --workspace=@dbes/public-portal run start    # http://127.0.0.1:3001
npm.cmd --workspace=@dbes/scrutiny-portal run start  # http://127.0.0.1:3002
npm.cmd --workspace=@dbes/admin-portal run start     # http://127.0.0.1:3003
D:\DBES\.venv\Scripts\python.exe -m http.server 3004 --bind 127.0.0.1 --directory apps\voter-mobile\build\web
```

> **Windows Firewall Note for Wi-Fi LAN APK Testing:** If another phone on the same Wi-Fi (`Airtel_Gautam`) cannot reach `http://<LAN_IP>:8000`, open **PowerShell as Administrator** once and allow inbound TCP ports:
> `New-NetFirewallRule -DisplayName "DBES LAN Demo" -Direction Inbound -Protocol TCP -LocalPort 8000,3001-3004 -Action Allow`

Generated local demo credentials and TOTP secrets are stored in `D:\DBES\.runtime\LOCAL_DEMO_CREDENTIALS.txt` (gitignored).

## Documentation Index

- [Project Overview](documentation/PROJECT_OVERVIEW.md)
- [Project Architecture](documentation/PROJECT_ARCHITECTURE.md)
- [Database Design & ER Diagram](documentation/DATABASE_DESIGN.md)
- [API Documentation](documentation/API_DOCUMENTATION.md)
- [Security Plan](documentation/SECURITY_PLAN.md)
- [Privacy Plan](documentation/PRIVACY_PLAN.md)
- [User Manual (DBES Voter & Public)](documentation/USER_MANUAL.md)
- [Scrutiny Officer Manual](documentation/SCRUTINY_MANUAL.md)
- [Administrator & Audit Manual](documentation/ADMIN_MANUAL.md)
- [Government Deployment Architecture](documentation/DEPLOYMENT_ARCHITECTURE.md)
- [Testing Strategy](documentation/TESTING_STRATEGY.md)
- [Development Roadmap](documentation/DEVELOPMENT_ROADMAP.md)
- [Known Limitations](documentation/KNOWN_LIMITATIONS.md)
- [Changelog](documentation/CHANGELOG.md)
- [Project Status](documentation/PROJECT_STATUS.md)
