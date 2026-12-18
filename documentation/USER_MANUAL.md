# DBES User Manual (DBES Voter & DBES Public)

> [!IMPORTANT]
> **FICTIONAL DEMONSTRATION ONLY**
> Do not submit real personal documents, Aadhaar/PAN IDs, or authentic Bar Council certificates into this demonstration prototype. Live ballot casting is not part of this software.

## Part A: Using DBES Public (`http://127.0.0.1:3001`)

1. **Language & Theme Controls**: Click **हिन्दी / English** in the top header to switch the interface language immediately; click **Dark / Light** to toggle high-legibility theme modes.
2. **Jurisdiction Filtering**: Use the top jurisdiction selector to compare **Ghaziabad Bar Association (GBA)** and **Bar Council of Uttar Pradesh (BCUP)** schedules, notices, and rules.
3. **Schedule & Calendar**: Open **Schedule & Calendar** to inspect election stages and key dates.
4. **Candidate Directory**: Open **Candidate Directory**, search by candidate name or post, and click **View Candidate Profile** for full manifesto summaries.
5. **Authorized Voter Roll**:
   - Under **GBA**, approved roll entries appear with serial number, display name, and **masked enrollment reference** (`UP/D****001`) — personal contact details are never displayed.
   - Under **BCUP**, the jurisdiction ruleset restricts public listing of individual advocate records and displays verified aggregate totals only.
6. **Results & Archive / Notices**: View historical certified demonstration results (`GBA-DEMO-2025`), aggregate turnout simulations, and download official bilingual notices.

## Part B: Using DBES Voter (`apps/voter-mobile` — Android / iOS / Web `:3004`)

1. **Sign In or Demo Registration**:
   - Sign in using a seeded demo advocate account from `D:\DBES\.runtime\LOCAL_DEMO_CREDENTIALS.txt`, or switch to **New Demo Registration** to create a new fictional profile under `GBA` or `BCUP`.
2. **Profile & Enrollment Info (`Profile & Docs` Tab)**:
   - View your **Verification Status** and **Eligibility Status** labels (`Submitted`, `Under Review`, `Verified`, `Rejected`, `Additional Information Required`, `Appeal Pending`).
   - Edit practice city, chamber demo address, or CoP reference.
   - Upload fictional demonstration documents (`Enrollment Certificate`, `CoP Certificate`, `Bar Dues Receipt`, `Chamber Declaration`). Uploaded files are checksummed (SHA-256) and queued for human officer review.
3. **Elections & Notices (`Elections` Tab)**: Browse current schedules, approved candidate profiles, and official circulars.
4. **Complaints & Appeals (`Complaints & Appeals` Tab)**:
   - Submit confidential complaints (`Electoral Roll Error`, `Nomination Dispute`, `Accessibility Issue`, `Technical Issue`) and receive a tracking code (`CMP-GBA-...`).
   - File an appeal against a verification/eligibility decision. Your prior decision snapshot is preserved immutably for appellate officer review.
5. **Notifications, Accessibility & Security (`Alerts & Settings` Tab)**:
   - Read bilingual notifications and mark them read.
   - Enable **High Contrast Display Mode** or adjust **Text Size Scale (0.9x–1.4x)**.
   - Change your password or generate a TOTP MFA setup secret.
