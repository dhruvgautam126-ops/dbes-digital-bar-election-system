# DBES Privacy & Data Protection Plan

> [!IMPORTANT]
> **NO COMPLIANCE CLAIM WITHOUT FORMAL ASSESSMENT**
> This document outlines privacy-by-design measures inspired by India's **Digital Personal Data Protection Act (DPDP)** principles (purpose limitation, data minimization, consent notice, security safeguards, retention & grievance redressal). Formal legal review and Data Protection Impact Assessment (DPIA) are mandatory prior to any real-world institutional use.

## 1. Fictional Demonstration Data Rule

- Every seeded advocate profile, document, complaint, nomination, and result record in this repository is **100% fictional**.
- Uploaded files in local demonstration mode must carry fictional/sample test documents only (`advocate_documents.is_fictional_demo = true`).
- Real Aadhaar numbers, PAN numbers, real Bar Council enrollment numbers, or live advocate personal data must **never** be placed in this repository or demo database.

## 2. Strict Public vs. Restricted Data Boundaries

| Data Category | DBES Public (`GET /api/v1/public/*`) | DBES Voter (Authenticated Advocate Self) | DBES Scrutiny (Scoped Officer) | DBES Admin & Audit |
| --- | --- | --- | --- | --- |
| Announcements, Schedules, Notices | Public (EN & HI) | Yes | Yes | Yes |
| Approved Candidate Directory & Manifestos | Public (Approved only) | Yes | Yes | Yes |
| Authorized Voter Roll | Only if jurisdiction ruleset permits (`roll_serial`, `name`, `masked_enrollment_ref`, `status`) | Own entry + public roll | Full jurisdiction roll | Full jurisdiction roll |
| Private Email, Chamber Address, Profile Edits | **NEVER EXPOSED** | Self only | Assigned jurisdiction review only | Controlled oversight |
| Uploaded Verification Documents | **NEVER EXPOSED** | Self only | Assigned jurisdiction scrutiny only | Audit metadata only (checksums/counts) |
| Internal Scrutiny Notes & Discrepancy Flags | **NEVER EXPOSED** | Summary decision reason only | Scoped officers | Scoped oversight |
| Confidential Complaints | **NEVER EXPOSED** | Own submitted complaints | Scoped triage (if authorized) | Complaint oversight |

## 3. Identity Separation

Personal identity details (`users`, `advocates`, `advocate_documents`) are stored independently from election governance entities (`electoral_roll_entries`, `nominations`, `candidates`, `tally_runs`). Public roll entries use masked enrollment references (e.g., `UP/DEMO/****104`) and never disclose personal contact information.

## 4. Data Subject Rights & Governance Workflows (Design Target)

- **Notice & Language**: Bilingual English/Hindi privacy & demo-mode notices on registration and portals.
- **Correction & Grievance**: Non-destructive `correction_requests` and confidential `complaints` with unique tracking codes.
- **Retention & Soft Deletion**: User deactivation preserves audit referential integrity without exposing inactive profiles publicly.
