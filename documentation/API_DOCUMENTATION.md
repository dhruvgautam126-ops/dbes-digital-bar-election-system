# DBES REST API Documentation (`/api/v1`)

> [!NOTE]
> Interactive OpenAPI / Swagger UI is served automatically when the local FastAPI backend runs at `http://127.0.0.1:8000/docs` (ReDoc at `http://127.0.0.1:8000/redoc`).

## 1. API Design Standards

- **Base Prefix**: `/api/v1`
- **Authentication**: `Authorization: Bearer <access_token>` (JWT bound to a revocable stateful record in `user_sessions`).
- **Restricted MFA**: Officer and administrator endpoints require `mfa_verified = true` when MFA is enabled on the account.
- **Error Envelope**:
  ```json
  {
    "error": {
      "code": "cross_jurisdiction_denied",
      "message": "Access denied: your account is not authorized for this jurisdiction.",
      "message_en": "...",
      "message_hi": "...",
      "request_id": "uuid"
    }
  }
  ```
- **Prohibited Endpoints**: Any path matching `/(vote|cast-ballot|ballots|live-voting)(/|$)` is strictly rejected with `404 out_of_scope_live_voting_prohibited`.

## 2. Endpoint Reference by Domain Module

### Health (`/api/v1/health`)
- `GET /api/v1/health` — Liveness probe + demo-mode status (`live_voting_enabled: false`).
- `GET /api/v1/health/ready` — Readiness probe testing live PostgreSQL connectivity.

### Authentication & Sessions (`/api/v1/auth`)
- `POST /api/v1/auth/register` — Self-register fictional demo advocate under `GBA` or `BCUP`.
- `POST /api/v1/auth/login` — Argon2id credential check, login throttling/lockout, optional TOTP MFA challenge.
- `POST /api/v1/auth/mfa/verify` — Complete MFA challenge using 6-digit TOTP code.
- `POST /api/v1/auth/mfa/setup` & `POST /api/v1/auth/mfa/enable` — Enroll and activate TOTP MFA.
- `POST /api/v1/auth/refresh` — Rotate refresh token via stateful `user_sessions`.
- `POST /api/v1/auth/logout` — Immediately revoke active session.
- `POST /api/v1/auth/password-recovery/request` & `/confirm` — Non-enumerating account recovery workflow.
- `GET /api/v1/auth/me` & `PATCH /api/v1/auth/me/preferences` & `POST /api/v1/auth/me/change-password`.

### Users, RBAC & Officers (`/api/v1/users`)
- `GET /api/v1/users/roles` — List system RBAC roles.
- `GET /api/v1/users/` — Jurisdiction-scoped paginated user directory.
- `POST /api/v1/users/{user_id}/roles` — Assign jurisdiction-scoped role.
- `DELETE /api/v1/users/role-assignments/{assignment_id}` — Revoke role & terminate active sessions.
- `GET /api/v1/users/officers` & `POST /api/v1/users/officers` — Officer roster and appointments.

### Advocates & Demo Documents (`/api/v1/advocates`)
- `GET /api/v1/advocates/me` & `PATCH /api/v1/advocates/me` — Advocate self-profile and accessibility prefs.
- `POST /api/v1/advocates/me/documents` — Upload fictional demo file (`is_fictional_demo=true`, max 5 MB, SHA-256 hashed).
- `GET /api/v1/advocates/` & `GET /api/v1/advocates/{id}` — Jurisdiction-scoped scrutiny queue and detail.
- `GET /api/v1/advocates/lookup-enrollment` — Scoped enrollment reference match lookup.
- `POST /api/v1/advocates/documents/{id}/review` — Officer document checklist review (`accepted`, `flagged`, `rejected`).

### Jurisdictions & Elections (`/api/v1/jurisdictions`, `/api/v1/elections`)
- `GET /api/v1/jurisdictions/` — List `GBA` and `BCUP`.
- `GET` & `POST /api/v1/jurisdictions/{id}/rulesets` — Read & append versioned rulesets.
- `GET` & `POST /api/v1/elections/`, `PATCH /api/v1/elections/{id}` — Election lifecycle & schedule management.
- `GET /api/v1/elections/{id}/roll` — Restricted electoral roll entries.
- `GET /api/v1/elections/notices` & `POST /api/v1/elections/{id}/notices` — Official bilingual notices.

### Eligibility, Nominations, Candidates & Scrutiny (`/api/v1/eligibility`, `/api/v1/nominations`, `/api/v1/candidates`, `/api/v1/scrutiny`)
- `POST /api/v1/eligibility/reviews/{advocate_id}/run-advisory-check` — Advisory discrepancy alerts (`can_auto_reject=false`).
- `POST /api/v1/eligibility/reviews/{advocate_id}/decide` — Human-only eligibility determination & roll sync.
- `GET` & `POST /api/v1/nominations/`, `POST /api/v1/nominations/{id}/scrutiny` — Nominations & proposer/seconder verification.
- `GET` & `PATCH /api/v1/candidates/` — Candidate profiles & public manifesto approval.
- `GET /api/v1/scrutiny/dashboard`, `/reviews`, `POST /api/v1/scrutiny/assignments` — Officer workload & deadlines.
- `GET`, `POST /api/v1/scrutiny/objections`, `POST /api/v1/scrutiny/objections/{id}/resolve` — Formal objections.

### Grievances, Notifications, Audit, Results, Reporting & Public
- `GET` & `POST /api/v1/appeals/`, `POST /api/v1/appeals/{id}/decide` — Appeals preserving prior decision snapshots.
- `GET` & `POST /api/v1/complaints/`, `PATCH /api/v1/complaints/{id}/triage` — Confidential complaint handling.
- `GET /api/v1/notifications/` & `POST /api/v1/notifications/{id}/read` — Bilingual notification centre.
- `GET /api/v1/audit/events`, `/verify-chain`, `/security-events`, `POST /security-events/{id}/resolve`.
- `GET` & `POST /api/v1/results/tally-runs`, `/certified`, `/{id}/verify`, `/{id}/certify`, `/{id}/publish`.
- `GET /api/v1/reporting/scrutiny.csv`, `/scrutiny.pdf`, `/audit.csv`, `/audit.pdf`.
- `GET`, `POST /api/v1/admin/corrections`, `POST /api/v1/admin/corrections/{id}/decide`, `/system-health`, `/backups`, `/settings`, `/reconciliation/{election_id}`.
- `GET /api/v1/public/overview`, `/elections`, `/notices`, `/candidates`, `/voter-roll/{election_id}`, `/results` — Unauthenticated privacy-filtered public facade.
