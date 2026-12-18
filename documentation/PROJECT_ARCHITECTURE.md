# DBES Project Architecture

## 1. Monorepo Architecture

DBES uses a modular monorepo layout under `D:\DBES` separating backend services, shared frontend UI primitives, four independent client applications, operational scripts, and institutional documentation:

```text
D:\DBES\
├── backend/                     # FastAPI REST API, SQLAlchemy 2 models, Alembic migrations, Pytest suite
│   ├── app/
│   │   ├── main.py              # FastAPI app factory, security headers, CORS, rate limiter, routers
│   │   ├── config.py            # Environment-driven Pydantic Settings (no hardcoded prod secrets)
│   │   ├── database.py          # SQLAlchemy 2 engine, session lifecycle, health probe
│   │   ├── seed.py              # Idempotent fictional demo dataset generator (GBA & BCUP)
│   │   ├── core/                # Argon2id, JWT, TOTP MFA, RBAC & jurisdiction guards, audit hash-chain
│   │   ├── auth/                # Login, MFA challenge, refresh/revoke sessions, recovery requests
│   │   ├── users/               # User directory, role assignments, jurisdiction scopes
│   │   ├── advocates/           # Advocate registration, profile management, demo document storage
│   │   ├── jurisdictions/       # GBA & BCUP metadata, rulesets, isolation boundaries
│   │   ├── elections/           # Election lifecycle, schedules, notices, electoral roll entries
│   │   ├── eligibility/         # Advisory discrepancy checks & human eligibility determinations
│   │   ├── candidates/          # Candidate profiles & public manifesto metadata
│   │   ├── nominations/         # Nomination filings, proposer/seconder refs, scrutiny disposition
│   │   ├── scrutiny/            # Officer assignments, checklists, review history, objections, CSV/PDF export
│   │   ├── complaints/          # Confidential complaints, triage, investigation notes
│   │   ├── appeals/             # Appeals against verification/eligibility/nomination decisions
│   │   ├── notifications/       # Bilingual in-app notifications & acknowledgement tracking
│   │   ├── audit/               # Append-only hash-chained audit logs, verification check, exports
│   │   ├── results/             # Fictional tally-run demos, recount requests, dual-officer certification
│   │   ├── reporting/           # Scrutiny summaries, reconciliation reports, audit CSV/PDF generators
│   │   ├── public/              # Privacy-filtered unauthenticated public endpoints
│   │   └── admin/               # System health, backup registry, security events, dual-control corrections
│   ├── migrations/              # Alembic database migration scripts
│   └── tests/                   # Unit, API, DB, auth, RBAC, jurisdiction isolation & privacy tests
├── packages/
│   └── ui-design-system/        # Shared institutional palette, typography, i18n (EN/HI), accessible UI components
├── apps/
│   ├── public-portal/           # Next.js App 2: DBES Public (port 3001)
│   ├── scrutiny-portal/         # Next.js App 3: DBES Scrutiny (port 3002)
│   ├── admin-portal/            # Next.js App 4: DBES Audit & Administration (port 3003)
│   └── voter-mobile/            # Flutter App 1: DBES Voter (Android / iOS / Web on port 3004)
├── documentation/               # Architecture, DB, API, security, privacy, manuals, deployment, status
├── scripts/                     # Windows PowerShell helpers for PostgreSQL, migrations, servers, tests
└── .github/workflows/           # CI pipeline configuration
```

## 2. System & Trust Boundary Diagram

```mermaid
flowchart LR
    subgraph Clients["Client Applications (Untrusted Edge)"]
        V["DBES Voter\n(Flutter: Android/iOS/Web :3004)"]
        P["DBES Public\n(Next.js :3001)"]
        S["DBES Scrutiny\n(Next.js :3002)"]
        A["DBES Audit & Admin\n(Next.js :3003)"]
    end

    subgraph SecurityLayer["API Gateway / FastAPI Edge Controls"]
        HDR["Security Headers + CORS"]
        RL["Rate Limiter & Login Throttle"]
        AUTH["JWT + Stateful Session + TOTP MFA"]
        RBAC["RBAC + Jurisdiction Scope Guard"]
    end

    subgraph BackendModules["FastAPI Domain Modules (/api/v1)"]
        PUB["Public Read Facade\n(Privacy-Filtered)"]
        ADV["Advocates & Docs"]
        SCR["Scrutiny, Eligibility,\nObjections & Appeals"]
        ELC["Elections, Rulesets,\nNominations & Candidates"]
        ADM["Admin, Corrections &\nResult Certification"]
        AUD["Append-Only Audit\n(SHA-256 Chain) & Security Events"]
    end

    subgraph DataLayer["Persistence (PostgreSQL 17)"]
        PG[("PostgreSQL 17\ndbes_demo\nUUID PKs + FK + Triggers")]
        FS[("Fictional Demo Storage\n(Non-PII Simulated Files)")]
    end

    P -->|Unauthenticated HTTPS/HTTP| HDR
    V -->|Bearer JWT + Session| HDR
    S -->|Bearer JWT + MFA Verified| HDR
    A -->|Bearer JWT + MFA Verified| HDR

    HDR --> RL --> AUTH --> RBAC
    RBAC --> PUB & ADV & SCR & ELC & ADM
    ADV & SCR & ELC & ADM --> AUD
    PUB & ADV & SCR & ELC & ADM & AUD --> PG
    ADV --> FS
```

## 3. Core Architectural Principles

1. **Identity Separation vs. Ballot Secrecy Clarity**: Personal advocate records (`advocates`, `advocate_documents`) are cleanly separated from election participation tables (`electoral_roll_entries`, `nominations`, `candidates`), and zero ballot-casting or vote-choice tables exist in DBES.
2. **Backend-Enforced Jurisdiction Isolation**: Every restricted endpoint checks `user_jurisdiction_scopes` and `user_roles` in SQL/service logic. Having a role in `GBA` provides zero access to `BCUP` restricted data.
3. **Human-in-the-Loop Governance**: Automated checks produce advisory `discrepancy_flags` only. Eligibility status (`submitted`, `under_review`, `verified`, `rejected`, `additional_info_required`, `appeal_pending`) and nomination dispositions require an explicit human actor, written rationale, and immutable audit event.
4. **Separation of Duties & Non-Destructive Corrections**:
   - A requesting officer submits a `correction_request` containing `previous_value`, `corrected_value`, `reason`, and `evidence_reference`.
   - A **different** authorized officer must approve (`approving_officer_id != requesting_officer_id`), preserving historical records and appending an immutable `audit_event`.
   - Similarly, `certified_results` requires multi-stage workflow (`draft` -> `reconciliation_verified` -> `chief_admin_certified` -> `published`), with independent approvers and zero silent edits.
5. **Append-Only Tamper-Evident Audit Chain**: Each row in `audit_events` computes a SHA-256 `event_hash` over `(sequence_no, prev_hash, timestamp, actor_id, jurisdiction_id, action, target_type, target_id, payload_json)`, reinforced by a PostgreSQL `BEFORE UPDATE OR DELETE` trigger blocking mutation.

## 4. Major Technology Choices & Rationale

| Component | Selected Choice | Rationale |
| --- | --- | --- |
| Backend Framework | FastAPI + Pydantic v2 | Strong typed request/response contracts, automatic OpenAPI `/docs`, async/sync ergonomics, native dependency-injection security guards |
| ORM & Migrations | SQLAlchemy 2.1 + Alembic | Explicit declarative typing, PostgreSQL constraint/enum/JSONB/UUID support, repeatable schema migrations |
| Relational Database | PostgreSQL 17 | ACID transactions, UUIDs, JSONB rulesets, triggers for append-only audit protection, enterprise/NIC MeghRaj compatibility |
| Password & MFA | Argon2id (`argon2-cffi`) + PyJWT + PyOTP | Memory-hard password hashing resistant to GPU cracking; standard TOTP MFA for officer/admin accounts |
| Web Frontends | Next.js (TypeScript) + React + Tailwind | Server/client rendering, strict TypeScript type safety, accessible component composition, clean separation across 3 portals |
| Mobile App | Flutter 3.50 (Dart) | Single codebase targeting Android, iOS, and Web demonstration with shared material accessibility & localization |
| Automated Testing | Pytest + httpx + Jest/Vitest + Flutter Test | Full-stack verification from DB constraints and API isolation to UI rendering |
