# DBES Testing Strategy

## 1. Test Pyramid & Coverage Scope

1. **Backend Unit Tests (`pytest`)**: Password hashing (Argon2id), JWT & TOTP MFA verification, SHA-256 audit hash-chain computation & tamper detection, bilingual i18n formatting, advisory discrepancy detector (confirming zero auto-rejections).
2. **Database & Migration Tests (`pytest` + real PostgreSQL 17)**:
   - Alembic clean `upgrade head` against PostgreSQL.
   - Foreign keys, unique constraints, CHECK constraints (`is_fictional_demo = true`, `approving_officer_id <> requesting_officer_id`, `run_mode = 'fictional_simulation_only'`).
   - Append-only `audit_events` database trigger verification (confirming `UPDATE` / `DELETE` raises DB exception).
3. **Authentication, RBAC & Security Tests**:
   - Unauthenticated access blocked (`401`) on all restricted endpoints.
   - Login throttling & account lockout after repeated failures + `security_events` recorded.
   - Session revocation immediately invalidates access/refresh tokens.
   - MFA enforcement for scrutiny/admin endpoints.
4. **Jurisdiction Isolation Tests**:
   - `GBA` scrutiny officer / admin blocked (`403`) from `BCUP` advocates, nominations, objections, complaints, and audit logs.
   - `BCUP` officer blocked (`403`) from `GBA` restricted records.
   - Cross-jurisdiction denial emits `cross_jurisdiction_denied` in `security_events`.
5. **Governance & Workflow Tests**:
   - Scrutiny officer cannot certify results (`403`).
   - Administrator cannot silently rewrite audit history (`405`/`403` + DB trigger).
   - Invalid/non-existent advocate enrollment references rejected (`404`/`422`).
   - Appeals snapshot and preserve `previous_decision_snapshot`.
   - Corrections preserve original record and block self-approval (`requesting_officer_id == approving_officer_id` -> `400`/`403`).
   - Public endpoints (`/api/v1/public/*`) verified never to return emails, private document keys, internal scrutiny notes, or confidential complaints.
   - Live voting / ballot-casting paths strictly absent (`404`).
6. **Frontend Component & Integration Tests**:
   - `@dbes/ui-design-system` & Next.js portal tests (Vitest / Testing Library or Node test runner + Playwright browser E2E).
   - Flutter `flutter test` & `flutter analyze` for DBES Voter.
7. **Backup & Recovery Verification**:
   - Run `pg_dump`, verify SHA-256 checksum and non-empty SQL restore into a verification database.

## 2. Test Execution Policy
No feature or phase is marked complete until its automated tests are executed after the final edit and observed passing without skipped assertions.
