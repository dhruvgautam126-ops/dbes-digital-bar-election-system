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
3. **In-Memory Rate Limiter & Laptop Concurrency**: Current `SlidingWindowRateLimiter` stores request counters in process memory (`240 req/min` per client IP) and runs as a single development worker (`pool_size=10, max_overflow=20`). On shared Bar Association court Wi-Fi NAT or 4,000 concurrent devices polling every 12s, production scaling requires Nginx/CDN static caching, multi-worker ASGI behind PgBouncer, Redis rate limiting keyed by authenticated user/route, and longer polling intervals or SSE push. Isolated PostgreSQL load testing (`scripts/run_28k_simulation_benchmark.py` against `dbes_sim_bench`) verified all `28,000` simulated voters (`7 seats x 4,000/seat`), blocking `350/350` duplicates (`HTTP 409`).
4. **Plaintext TOTP Storage in Demo DB**: `users.mfa_secret_encrypted` stores Base32 TOTP seeds directly in local demonstration mode; production deployment must encrypt column values using an HSM/KMS envelope key.
5. **Mobile & Desktop Runtime Verification**: **DBES Voter** (`apps/voter-mobile`) was analyzed, widget-tested across 360px mobile and 1280x800 desktop viewports (`3/3`), compiled into an installable Web/PWA bundle (`:3004`), AND compiled into a universal multi-ABI release Android APK (`D:\DBES\releases\dbes-voter-demo.apk`, `minSdkVersion: 24`, verified via `aapt2`). Native Windows Desktop (`windows/`) and Linux (`linux/`) Flutter projects are scaffolded and compiled cleanly in GitHub Actions CI (`windows-latest` / `ubuntu-latest`), because Visual Studio C++ Desktop tools are not installed on this local Windows host (use `scripts\launch_voter_desktop.bat` for local Chrome/Edge Desktop app mode or download the GitHub Release desktop bundle). Physical USB Android device installation (`adb devices -l` empty) and iOS `.ipa` compilation (macOS Xcode required) remain unexecuted locally.
6. **Simulated Local OTP Only**: Phone/Gmail/CoP OTP authentication in demonstration mode displays a simulated 6-digit preview locally (`otp_sent_simulated = true`) and never connects to real SMS gateways, telecom operators, Gmail APIs, or Bar Council of India CoP registries.
7. **PowerShell Host Execution Policy**: Host policy restricts unsigned `.ps1` execution; operational commands run through cross-platform Python CLI `scripts/dbes_ctl.py` (or `npm.cmd`) cleanly without modifying host security policies.
