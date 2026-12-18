# DBES Development Roadmap

## Implemented Demonstration Roadmap (Phases 0–11)

- **Phase 0 — Project Initialization**: Monorepo layout, Git initialization, `.env.example`, portable PostgreSQL 17 runtime, Python `.venv`, core architecture/DB/security documentation.
- **Phase 1 — Backend Foundation**: FastAPI app factory, Pydantic settings, SQLAlchemy 2 models (29 tables), Alembic migrations, PostgreSQL append-only audit trigger, health checks, idempotent GBA & BCUP fictional demo seed.
- **Phase 2 — Authentication & User Management**: Argon2id, JWT + stateful `user_sessions`, TOTP MFA for officers/admins, login throttling, account recovery requests, RBAC + jurisdiction guards.
- **Phase 3 — Advocate Management**: Advocate registration, profile editing, fictional demo document uploads with SHA-256 checksums, 6-state status labels (`Submitted`, `Under Review`, `Verified`, `Rejected`, `Additional Information Required`, `Appeal Pending`).
- **Phase 4 — Election Management**: `GBA` and `BCUP` independent jurisdictions, configurable `election_rulesets`, elections, bilingual schedules/notices, electoral roll entries, nominations, candidate directory.
- **Phase 5 — Scrutiny Application**: Restricted Next.js portal (`:3002`), officer assignment, enrollment ref matching, document checklist, advisory duplicate/missing alerts, manual human eligibility decisions, objections, appeals, CSV/PDF reports.
- **Phase 6 — Public Portal**: Responsive Next.js portal (`:3001`), bilingual homepage, announcements, calendar, candidate directory & profiles, ruleset-gated authorized voter roll, aggregate turnout demo, certified result publication, historical archive, downloads.
- **Phase 7 — Audit & Administration**: Restricted Next.js portal (`:3003`), RBAC/officer management, election config, complaint oversight, scrutiny SLA monitor, SHA-256 hash-chained audit viewer & verifier, security monitor, health/backup dashboard, dual-approval corrections, reconciliation & result certification workflow.
- **Phase 8 — Voter Application**: Flutter app (`apps/voter-mobile`) for Android, iOS & Web (`:3004`), advocate registration/login, profile & enrollment view, fictional document upload, 6-state verification/eligibility status, notices, calendar, candidates, complaints, appeals, notifications, EN/HI switch, accessibility settings, security settings.
- **Phase 9–11 — Integration, Quality, Security & Release**: Full Pytest + web + Flutter test suites, Playwright browser E2E & screenshots across all 4 apps, backup/recovery test, complete user/admin/scrutiny manuals, known limitations, and final status report.

## Future Institutional Roadmap (Post-Demonstration, Subject to Approval)
1. Formal legal rule alignment with Bar Council of Uttar Pradesh & Ghaziabad Bar Association bylaws.
2. NIC / MeghRaj containerization, HSM-backed signing keys, and independent CERT-In empanelled VAPT audit.
3. Optional integration with authorized e-Sign / DigiLocker or official Bar Council verification registries (only under formal MoU & API authorization).
4. Dedicated physical booth check-in / offline poll-book synchronization module (strictly decoupled from ballot secrecy design).
