# DBES 7-Seat x 4-Candidate x 28,000-Voter Simulation & Load Benchmark Report

> **Scope Notice:** Executed strictly in the isolated `dbes_sim_bench` database using fictional voter IDs (`VOT-S1-0001`..`VOT-S7-4000`). Live legally binding online ballot casting remains **disabled** in DBES (`DBES_ALLOW_LIVE_VOTING=false`).

- **Timestamp (UTC):** `2026-12-20T06:32:54.820330+00:00`
- **Seats Simulated:** `7` (`4` standing candidates per seat = `28` candidates total)
- **Simulated Voters Created:** `28,000` (`4,000` distinct voters per seat)
- **Total Votes Recorded & Reconciled:** `28,000` (`all_seats_exact_4000=True`)
- **Duplicate Voter Constraint Checks:** `350 / 350` rejected (`HTTP 409` via PostgreSQL `UNIQUE(seat_code, voter_ref)`)

## Server Throughput & Latency Metrics

| Profile | Workers / Pool | Requests | Voters Committed | Duration (s) | Throughput | p50 (ms) | p95 (ms) | Errors |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Phase 1: Single-Voter Unbatched HTTP | 1 worker (`pool=10+20`) | 350 | 350 | 53.35 | 6.6 req/s | 2222.5 | 7317.7 | 0 |
| Phase 2: 2-Worker Cohort HTTP (Full 28K) | 2 workers (`pool=15+15`/worker) | 277 | 27,650 | 36.86 | 750.1 voters/s | 1820.01 | 3617.04 | 0 |

## Per-Seat Tally Results (4,000 Simulated Voters per Seat)

| Seat | Total Simulated | Leading Candidate | C1 Votes | C2 Votes | C3 Votes | C4 Votes |
| --- | ---: | --- | ---: | ---: | ---: | ---: |
| Seat 1 — President | 4,000 | Adv. Arvind Pratap Singh (Sim Demo) (1,464) | 1,464 | 1,042 | 903 | 591 |
| Seat 2 — Senior Vice President | 4,000 | Adv. Devendra Kaushik (Sim Demo) (1,336) | 1,336 | 1,228 | 886 | 550 |
| Seat 3 — Vice President | 4,000 | Adv. Saurabh Verma (Sim Demo) (1,438) | 1,438 | 957 | 962 | 643 |
| Seat 4 — General Secretary | 4,000 | Adv. Vikramaditya Joshi (Sim Demo) (1,576) | 1,576 | 1,115 | 725 | 584 |
| Seat 5 — Joint Secretary | 4,000 | Adv. Naveen Tyagi (Sim Demo) (1,202) | 1,202 | 1,133 | 1,012 | 653 |
| Seat 6 — Treasurer | 4,000 | Adv. Rajeev Garg (Sim Demo) (1,423) | 1,423 | 1,057 | 856 | 664 |
| Seat 7 — Library & Welfare Secretary | 4,000 | Adv. Alok Srivastav (Sim Demo) (1,317) | 1,317 | 1,113 | 896 | 674 |
