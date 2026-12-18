# DBES Database Design & Entity-Relationship Architecture

> [!IMPORTANT]
> **NO BALLOT OR VOTE-CHOICE DATABASE**
> In strict adherence to DBES scope boundaries, this schema manages election administration, advocate verification, scrutiny, grievances, audit integrity, and fictional result-workflow demonstration only. There are **no ballot tables, no voter-to-candidate vote mappings, and no live voting columns**.

## 1. Design Standards

- **Engine**: PostgreSQL 17 (`dbes_demo` locally; Government/NIC PostgreSQL cluster target).
- **Primary Keys**: `UUID` (`uuid.uuid4()`) across all domain entities, with `sequence_no BIGSERIAL` on `audit_events` for deterministic hash-chain ordering.
- **Referential Integrity**: Explicit foreign keys, unique constraints, and `CHECK` constraints (e.g., 6-state status enums, `is_fictional_demo = true`, separation of duties `approving_officer_id <> requesting_officer_id`, non-live tally mode `run_mode = 'fictional_simulation_only'`).
- **Timestamps & Soft Deletion**: `created_at` and `updated_at` (`TIMESTAMPTZ`) on mutable tables; `soft_deleted_at` only on revocable user/record references where historical audit continuity must be preserved.
- **Identity Separation**: Personal advocate records (`users`, `advocates`, `advocate_documents`) are structurally separated from election participation tables (`electoral_roll_entries`, `nominations`, `candidates`).
- **Append-Only Audit Trigger**: PostgreSQL `BEFORE UPDATE OR DELETE` trigger on `audit_events` prevents silent modification or deletion at the database engine layer.

## 2. Entity-Relationship Diagram

```mermaid
erDiagram
    JURISDICTIONS ||--o{ ELECTIONS : "governs"
    JURISDICTIONS ||--o{ ELECTION_RULESETS : "configures"
    JURISDICTIONS ||--o{ USER_ROLE_ASSIGNMENTS : "scopes"
    JURISDICTIONS ||--o{ ADVOCATES : "enrolls"
    JURISDICTIONS ||--o{ PUBLIC_NOTICES : "publishes"

    USERS ||--o{ USER_ROLE_ASSIGNMENTS : "holds"
    ROLES ||--o{ USER_ROLE_ASSIGNMENTS : "defines"
    ROLES ||--o{ ROLE_PERMISSIONS : "grants"
    PERMISSIONS ||--o{ ROLE_PERMISSIONS : "checked_by"
    USERS ||--o{ USER_SESSIONS : "authenticates"
    USERS ||--o| ADVOCATES : "owns_profile"
    USERS ||--o{ ELECTION_OFFICERS : "appointed_as"
    USERS ||--o{ NOTIFICATIONS : "receives"

    ADVOCATES ||--o{ ADVOCATE_DOCUMENTS : "submits_demo"
    ADVOCATES ||--o{ ELECTORAL_ROLL_ENTRIES : "listed_on"
    ADVOCATES ||--o{ ELIGIBILITY_REVIEWS : "reviewed_in"
    ADVOCATES ||--o{ NOMINATIONS : "files"
    ADVOCATES ||--o{ CANDIDATES : "stands_as"

    ELECTIONS ||--o{ ELECTION_RULESETS : "bound_by"
    ELECTIONS ||--o{ ELECTORAL_ROLL_ENTRIES : "contains"
    ELECTIONS ||--o{ CANDIDATES : "features"
    ELECTIONS ||--o{ NOMINATIONS : "receives"
    ELECTIONS ||--o{ OBJECTIONS : "tracks"
    ELECTIONS ||--o{ APPEALS : "adjudicates"
    ELECTIONS ||--o{ COMPLAINTS : "logs"
    ELECTIONS ||--o{ TALLY_RUNS : "simulates"
    ELECTIONS ||--o{ CERTIFIED_RESULTS : "certifies_demo"

    TALLY_RUNS ||--o{ CERTIFIED_RESULTS : "supports"
    USERS ||--o{ AUDIT_EVENTS : "acts_in"
    USERS ||--o{ CORRECTION_REQUESTS : "requests_or_approves"
    USERS ||--o{ SECURITY_EVENTS : "triggers"
```

## 3. Core Tables Summary (29 Tables)

| # | Table | Purpose & Key Constraints |
| --- | --- | --- |
| 1 | `users` | Account credentials (Argon2id hash), MFA secret, lockout counters, language (`en`/`hi`) |
| 2 | `roles` | Institutional roles (`advocate`, `scrutiny_officer`, `chief_scrutiny_officer`, `election_admin`, `auditor`, `super_admin`) |
| 3 | `permissions` | Fine-grained RBAC capability keys (`module:action`) |
| 4 | `role_permissions` | Many-to-many join between roles and permissions |
| 5 | `user_role_assignments` | Scopes a user's role to a specific `jurisdiction_id` (enforcing GBA vs BCUP isolation) |
| 6 | `user_sessions` | Stateful refresh/session records with revocation, IP, expiry, and `mfa_verified` state |
| 7 | `jurisdictions` | `GBA` (Ghaziabad Bar Association) and `BCUP` (Bar Council of Uttar Pradesh) |
| 8 | `advocates` | Advocate enrollment metadata, 6-state `verification_status` and `eligibility_status`, accessibility prefs |
| 9 | `advocate_documents` | Fictional demo document metadata (`is_fictional_demo = true` CHECK constraint, SHA-256 hash) |
| 10 | `elections` | Election definitions, lifecycle stage, bilingual titles, schedule milestones JSONB |
| 11 | `election_rulesets` | Jurisdiction-specific tenure, CoP, bar dues, proposer counts, public roll visibility flags |
| 12 | `electoral_roll_entries` | Election-specific roll entries referencing human verification officer & rationale |
| 13 | `eligibility_reviews` | Human scrutiny reviews + advisory `automated_flags` (never auto-rejects) |
| 14 | `candidates` | Publicly approved candidate directory profiles and bilingual manifesto summaries |
| 15 | `nominations` | Candidate nominations, proposer/seconder refs, scrutiny disposition |
| 16 | `scrutiny_reviews` | Assignment tracking, checklists, deadlines, discrepancy alerts, review history |
| 17 | `objections` | Formal objections against roll entries, nominations, or candidates with officer resolution |
| 18 | `appeals` | Appeals preserving `previous_decision_snapshot` JSONB before appellate review |
| 19 | `complaints` | Confidential grievances (`tracking_code`, `is_confidential`, restricted internal notes) |
| 20 | `election_officers` | Officer designations, workload caps, and jurisdiction appointment windows |
| 21 | `notifications` | Bilingual user notifications with read timestamps |
| 22 | `audit_events` | Append-only SHA-256 hash-chained log (`prev_hash`, `event_hash`), protected by DB trigger |
| 23 | `correction_requests` | Non-destructive correction workflow with `approving_officer_id <> requesting_officer_id` check |
| 24 | `tally_runs` | Fictional aggregate demonstration runs (`run_mode = 'fictional_simulation_only'` CHECK) |
| 25 | `certified_results` | Multi-stage result workflow with dual-officer separation check |
| 26 | `system_settings` | Jurisdiction/global configuration values |
| 27 | `security_events` | Failed logins, lockouts, cross-jurisdiction denials, rate-limit and MFA alerts |
| 28 | `public_notices` | Bilingual public announcements, schedules, and downloadable notice metadata |
| 29 | `backup_records` | Backup verification registry for the DBES Audit & Admin health monitor |

## 4. Jurisdiction Ruleset Differences (GBA vs BCUP)

| Rule Parameter | Ghaziabad Bar Association (`GBA`) | Bar Council of Uttar Pradesh (`BCUP`) |
| --- | --- | --- |
| Minimum Practice Years (Roll) | 1 year local bar practice | 0 years (valid State Bar Enrollment + active CoP) |
| Minimum Practice Years (Candidate) | 5 years (Executive/Officer-bearer demo) | 10 years (State Bar Council Member demo) |
| Certificate of Practice (CoP) Required | Yes | Yes (Strict AIBE/CoP verified flag) |
| Local Bar Dues Clearance Required | Yes | Not applicable (State council level) |
| Proposer / Seconder Count | 2 Proposers, 2 Seconders | 5 Proposers, 5 Seconders |
| Public Voter Roll Publication | Allowed (Serial, Name, Masked Ref, Status) | Restricted summary counts only (`false` by default) |
