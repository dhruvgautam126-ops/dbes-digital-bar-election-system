# DBES Audit & Administration Manual (`http://127.0.0.1:3003`)

## 1. Access Control & Jurisdiction Separation

**DBES Audit & Administration** serves Election Administrators, Chief Scrutiny Officers (oversight), Auditors, and System Super Administrators.
- Access requires MFA verification (`mfa_verified = true`).
- Jurisdiction-scoped administrators (`admin.gba@dbes.demo`, `admin.bcup@dbes.demo`) cannot view or mutate records belonging to the other jurisdiction.

## 2. Operational Modules

1. **Health & Backups**:
   - Inspect live PostgreSQL connectivity, total audit events, open complaints, and unresolved security events.
   - Review verified database backups with SHA-256 checksums and election reconciliation readiness.
2. **Elections & Notices**:
   - Create new demonstration elections under active jurisdiction rulesets and publish bilingual official notices directly to **DBES Public**.
3. **RBAC & Officers**:
   - Review appointed officers (`GBA-OFF-...`, `BCUP-OFF-...`) and jurisdiction-scoped role assignments. Revoking a role assignment immediately terminates active user sessions and logs an audit/security event.
4. **Complaint Oversight**:
   - Triage confidential complaints (`Investigating` / `Resolved`) with restricted internal notes that are never leaked publicly.
5. **Dual-Control Corrections (`Dual Corrections` Tab)**:
   - Historical records cannot be edited silently. Submit a `CorrectionRequest` specifying target UUID, previous value, corrected value, reason, and evidence reference.
   - A **different** authorized officer must click **Approve (Dual Control)**. Self-approval is blocked at both API and PostgreSQL `CHECK` constraint layers.
6. **Result Certification Workflow (`Result Certification` Tab — Demo Only)**:
   - Inspect fictional simulation tally runs (`run_mode = fictional_simulation_only`).
   - Execute the multi-officer workflow: **Initiate Draft** -> **1. Verify Reconciliation** (independent officer) -> **2. Certify (Demo)** (admin) -> **3. Publish to Public Portal**.
7. **Audit & Security**:
   - Click **Verify SHA-256 Audit Chain** to verify cryptographic continuity across every recorded event (`prev_hash` -> `event_hash`).
   - Inspect `security_events` (failed logins, account lockouts, cross-jurisdiction access attempts) and export **CSV** or **PDF** audit reports.
