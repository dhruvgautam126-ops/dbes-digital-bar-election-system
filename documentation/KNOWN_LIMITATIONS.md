# DBES Known Limitations & Scope Boundaries

> [!WARNING]
> This document enumerates architectural, legal, operational, and environment limitations of the current DBES demonstration release. Do not treat this demonstration platform as production-ready or legally approved without addressing every item below.

## 1. Intentional Legal & Scope Boundaries

1. **No Live Ballot Casting / Online Voting**: Ballot casting, vote-choice storage, and cryptographic tallying are intentionally absent (`DBES_ALLOW_LIVE_VOTING=false`, HTTP 404 scope guard on `/vote`, `/cast-ballot`, `/ballots`, `/live-voting`).
2. **Fictional Demonstration Data Only**: All seeded advocates, enrollment IDs, documents, complaints, tally runs (`run_mode = fictional_simulation_only`), and certified results are fictional.
3. **No Official Statutory Compliance Claim**: Although DBES incorporates DPDP-inspired data minimization and CERT-In-aligned telemetry design, **formal legal review, DPIA, and STQC/CERT-In VAPT certification have not been performed**.
4. **No Government Hosting Deployment**: Infrastructure blueprints target NIC / MeghRaj / MeitY-empanelled clouds conceptually, with zero external deployments or government credentials used.
5. **No Automated Legal Eligibility Determination**: Automated checks raise advisory discrepancy flags only (`can_auto_reject = false`); human scrutiny officers retain sole authority.

## 2. Environment & Technical Limitations (Current Release)

1. **Python Runtime Version**: Developed and verified on **Python 3.14.8** rather than Python 3.12 because Python 3.14.8 / 3.15.2 were installed on the host. `pyproject.toml` targets `>=3.12` and all pinned dependencies run via prebuilt binary wheels on 3.14.8.
2. **Portable Local PostgreSQL Runtime**: Local Windows execution uses EnterpriseDB PostgreSQL 17.12 portable binaries in `D:\DBES\.runtime\pgsql` on loopback port `55432` rather than a Windows system service or Docker Desktop (neither Docker nor system PostgreSQL was pre-installed, and `C:` drive had limited free space).
3. **In-Memory Rate Limiter**: Current `SlidingWindowRateLimiter` stores request counters in process memory (single-worker demonstration). Production horizontal scaling across multiple FastAPI workers requires a shared Redis store.
4. **Plaintext TOTP Storage in Demo DB**: `users.mfa_secret_encrypted` stores Base32 TOTP seeds directly in local demonstration mode; production deployment must encrypt column values using an HSM/KMS envelope key.
5. **Mobile Runtime Verification**: **DBES Voter** (`apps/voter-mobile`) was analyzed, widget-tested (including 360px mobile viewport), compiled into a Web bundle (`:3004`), AND compiled into a universal multi-ABI release Android APK (`D:\DBES\releases\dbes-voter-demo.apk`, `minSdkVersion: 24`, verified via `aapt2` on portable OpenJDK 17 + Android SDK in `.runtime/`). Physical Android device installation (`adb devices -l` showed no attached USB device during build) and iOS `.ipa` compilation (which requires macOS Xcode) remain unexecuted on this Windows host.
6. **Simulated Local OTP Only**: Phone/Gmail/CoP OTP authentication in demonstration mode displays a simulated 6-digit preview locally (`otp_sent_simulated = true`) and never connects to real SMS gateways, telecom operators, Gmail APIs, or Bar Council of India CoP registries.
7. **PowerShell Host Execution Policy**: Host policy restricts unsigned `.ps1` execution; operational commands run through cross-platform Python CLI `scripts/dbes_ctl.py` (or `npm.cmd`) cleanly without modifying host security policies.
