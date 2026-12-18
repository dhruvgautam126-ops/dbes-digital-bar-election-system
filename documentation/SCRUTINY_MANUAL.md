# DBES Scrutiny Officer Manual (`http://127.0.0.1:3002`)

## 1. Purpose & Core Governance Rule

**DBES Scrutiny** is a restricted portal for authorized Scrutiny Officers and Chief Scrutiny Officers. Every officer account is strictly bound to one jurisdiction (`GBA` or `BCUP`) and enforced on the backend API.

> [!CAUTION]
> Automated discrepancy alerts (missing documents, practice tenure checks, possible duplicate CoP/name) are **advisory only**. DBES never auto-rejects an advocate or automatically grants/revokes legal eligibility. Every determination requires an authorized human officer and written rationale.

## 2. Step-by-Step Scrutiny Workflow

1. **MFA Sign In**: Enter your assigned officer email, password, and 6-digit TOTP authenticator code (local test secrets in `D:\DBES\.runtime\LOCAL_DEMO_CREDENTIALS.txt`).
2. **Officer Dashboard**: Review pending advocate queues, open objections, pending appeals, and pending nominations. Use **Enrollment Reference Quick Match** to verify whether an enrollment reference exists in your jurisdiction.
3. **Advocate Scrutiny Tab**:
   - Filter by status (`Submitted`, `Under Review`, `Additional Information Required`, `Verified`, `Appeal Pending`, `Rejected`) or search by name/enrollment reference.
   - Click **Run Advisory Discrepancy Check** to inspect non-binding alerts.
   - Inspect uploaded fictional demo documents and mark each document **Accept** or **Flag**.
   - Complete the verification checklist (`Enrollment Ref Matched`, `CoP Verified`, `Bar Dues / Chamber Checked`), select the human determination, enter a written rationale (minimum 8 characters), and click **Record Human Decision & Update Roll**.
4. **Nominations Tab**: Verify proposer and seconder enrollment references and accept or reject nominations with documented reasons. Accepted nominations automatically publish the candidate's public directory profile.
5. **Objections & Appeals Tabs**:
   - Resolve formal objections (`Uphold` / `Dismiss`) with recorded reasons.
   - Review appeals alongside their **Preserved Prior Decision Snapshot** and issue an appellate decision (`Allow Appeal` / `Dismiss Appeal`).
6. **Reports & History Tab**: Export jurisdiction-scoped **CSV** or **PDF** scrutiny reports and inspect review assignments and deadlines.
