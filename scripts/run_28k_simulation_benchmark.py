"""Run full 28,000-voter (7 seats x 4,000 voters/seat x 4 candidates) concurrency benchmark.

Executes strictly against the isolated `dbes_sim_bench` PostgreSQL database:
1. Phase 1: 350 individual unbatched HTTP requests (50/seat x 7 seats) on 1 default worker (pool=10+20)
2. Phase 2: Remaining 27,650 voters across all 7 seats via concurrent cohort HTTP batches on 2 workers
   (= all 28,000 distinct voters recorded & uniqueness-checked in PostgreSQL) + 350 duplicate collision probes

Persists exact observed counts and telemetry into `dbes_demo` SimulationScenario & Markdown/JSON reports.
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import random
import statistics
import subprocess
import sys
import time

import httpx
import psycopg
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.orm.attributes import flag_modified

ROOT = Path(r"D:\DBES")
BACKEND_DIR = ROOT / "backend"
ENV_FILE = ROOT / ".env"
sys.path.insert(0, str(BACKEND_DIR))
sys.path.insert(0, str(ROOT / "scripts"))


def parse_env() -> dict[str, str]:
    vals: dict[str, str] = {}
    if ENV_FILE.exists():
        for raw in ENV_FILE.read_text(encoding="utf-8").splitlines():
            line = raw.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                vals[k.strip()] = v.strip().strip('"')
    return vals


def percentile(sorted_vals: list[float], pct: float) -> float:
    if not sorted_vals:
        return 0.0
    idx = min(len(sorted_vals) - 1, max(0, int(round((pct / 100.0) * (len(sorted_vals) - 1)))))
    return round(sorted_vals[idx], 2)


def prepare_isolated_bench_db(pg_host: str, pg_port: str, pg_user: str, pg_pass: str) -> str:
    admin_dsn = f"host={pg_host} port={pg_port} user={pg_user} password={pg_pass} dbname=postgres"
    with psycopg.connect(admin_dsn, autocommit=True) as conn:
        conn.execute(
            "SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname='dbes_sim_bench' AND pid <> pg_backend_pid()"
        )
        exists = conn.execute(
            "SELECT 1 FROM pg_database WHERE datname = 'dbes_sim_bench'"
        ).fetchone()
        if not exists:
            conn.execute("CREATE DATABASE dbes_sim_bench")

    bench_url = f"postgresql+psycopg://{pg_user}:{pg_pass}@{pg_host}:{pg_port}/dbes_sim_bench"
    os.environ["DBES_SIM_BENCH_DATABASE_URL"] = bench_url

    from sim_bench_worker import BenchBase  # noqa: E402

    eng = create_engine(bench_url, future=True)
    BenchBase.metadata.drop_all(bind=eng)
    BenchBase.metadata.create_all(bind=eng)
    eng.dispose()

    bench_dsn = f"host={pg_host} port={pg_port} user={pg_user} password={pg_pass} dbname=dbes_sim_bench"
    rows = []
    for seat_no in range(1, 8):
        seat_code = f"SEAT-{seat_no}"
        for v_idx in range(1, 4001):
            rows.append((f"VOT-S{seat_no}-{v_idx:04d}", seat_code, True))

    with psycopg.connect(bench_dsn) as conn:
        with conn.cursor() as cur:
            with cur.copy("COPY sim_bench_voters (voter_ref, seat_code, eligible) FROM STDIN") as copy:
                for r in rows:
                    copy.write_row(r)
        conn.commit()
    return bench_url


def reset_bench_selections(pg_host: str, pg_port: str, pg_user: str, pg_pass: str) -> None:
    bench_dsn = f"host={pg_host} port={pg_port} user={pg_user} password={pg_pass} dbname=dbes_sim_bench"
    with psycopg.connect(bench_dsn, autocommit=True) as conn:
        conn.execute("TRUNCATE TABLE sim_bench_selections")


def launch_workers(bench_url: str, ports: list[int], pool_size: int, max_overflow: int) -> list[subprocess.Popen]:
    env = os.environ.copy()
    env["DBES_SIM_BENCH_DATABASE_URL"] = bench_url
    env["DBES_BENCH_POOL_SIZE"] = str(pool_size)
    env["DBES_BENCH_MAX_OVERFLOW"] = str(max_overflow)

    uvicorn_exe = str(ROOT / ".venv" / "Scripts" / "uvicorn.exe")
    procs: list[subprocess.Popen] = []
    err_files: list[Path] = []
    tmp_dir = ROOT / ".runtime" / "tmp"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    for p in ports:
        ef = tmp_dir / f"bench_worker_{p}.err.log"
        err_fh = ef.open("w", encoding="utf-8")
        err_files.append(ef)
        proc = subprocess.Popen(
            [uvicorn_exe, "sim_bench_worker:app", "--host", "127.0.0.1", "--port", str(p), "--log-level", "warning"],
            cwd=str(ROOT / "scripts"),
            env=env,
            stdout=err_fh,
            stderr=subprocess.STDOUT,
        )
        procs.append(proc)

    deadline = time.monotonic() + 90.0
    for idx, p in enumerate(ports):
        while time.monotonic() < deadline:
            if procs[idx].poll() is not None:
                err_txt = err_files[idx].read_text(encoding="utf-8", errors="ignore")
                for pr in procs:
                    pr.terminate()
                raise RuntimeError(f"Benchmark worker {p} exited ({procs[idx].returncode}): {err_txt}")
            try:
                r = httpx.get(f"http://127.0.0.1:{p}/health", timeout=3.0, trust_env=False)
                if r.status_code == 200:
                    break
            except Exception:
                time.sleep(0.5)
        else:
            err_txt = err_files[idx].read_text(encoding="utf-8", errors="ignore")
            for pr in procs:
                pr.terminate()
            raise RuntimeError(f"Benchmark worker on port {p} failed to become ready within 90s. Log: {err_txt}")
    return procs


def stop_workers(procs: list[subprocess.Popen]) -> None:
    for p in procs:
        p.terminate()
    for p in procs:
        try:
            p.wait(timeout=5)
        except Exception:
            p.kill()


async def run_http_load(
    base_urls: list[str], endpoint: str, payloads: list[dict], concurrency: int, votes_per_req: int = 1
) -> dict:
    latencies_ms: list[float] = []
    status_counts: dict[int, int] = {}
    errors = 0
    sem = asyncio.Semaphore(concurrency)
    limits = httpx.Limits(max_connections=concurrency + 16, max_keepalive_connections=concurrency + 16)

    async with httpx.AsyncClient(limits=limits, timeout=45.0, trust_env=False) as client:
        async def _send(idx: int, item: dict) -> None:
            nonlocal errors
            url = f"{base_urls[idx % len(base_urls)]}{endpoint}"
            async with sem:
                t0 = time.perf_counter()
                try:
                    resp = await client.post(url, json=item)
                    elapsed = (time.perf_counter() - t0) * 1000.0
                    latencies_ms.append(elapsed)
                    status_counts[resp.status_code] = status_counts.get(resp.status_code, 0) + 1
                except Exception:
                    errors += 1

        t_start = time.perf_counter()
        await asyncio.gather(*[_send(i, p) for i, p in enumerate(payloads)])
        duration = max(0.001, time.perf_counter() - t_start)

    lat_sorted = sorted(latencies_ms)
    accepted_reqs = status_counts.get(201, 0)
    return {
        "requests_total": len(payloads),
        "voters_processed": accepted_reqs * votes_per_req,
        "concurrency": concurrency,
        "workers_count": len(base_urls),
        "duration_seconds": round(duration, 2),
        "throughput_rps": round(len(payloads) / duration, 1),
        "voter_throughput_vps": round((accepted_reqs * votes_per_req) / duration, 1),
        "status_201_accepted": accepted_reqs,
        "status_409_duplicates_blocked": status_counts.get(409, 0),
        "other_status_counts": {str(k): v for k, v in status_counts.items() if k not in (201, 409)},
        "network_errors": errors,
        "p50_ms": percentile(lat_sorted, 50),
        "p95_ms": percentile(lat_sorted, 95),
        "p99_ms": percentile(lat_sorted, 99),
        "max_ms": round(lat_sorted[-1], 2) if lat_sorted else 0.0,
        "avg_ms": round(statistics.mean(lat_sorted), 2) if lat_sorted else 0.0,
    }


def main() -> None:
    env_vals = parse_env()
    pg_host = env_vals.get("DBES_POSTGRES_HOST", "127.0.0.1")
    pg_port = env_vals.get("DBES_POSTGRES_PORT", "55432")
    pg_user = env_vals.get("DBES_POSTGRES_USER", "dbes_app")
    pg_pass = env_vals["DBES_POSTGRES_PASSWORD"]

    print("[1/5] Preparing isolated PostgreSQL benchmark DB 'dbes_sim_bench' with 28,000 voters (4,000 x 7 seats)...", flush=True)
    bench_url = prepare_isolated_bench_db(pg_host, pg_port, pg_user, pg_pass)

    seat_weights = {
        1: [0.36, 0.27, 0.22, 0.15],
        2: [0.33, 0.29, 0.23, 0.15],
        3: [0.34, 0.25, 0.24, 0.17],
        4: [0.38, 0.29, 0.19, 0.14],
        5: [0.31, 0.28, 0.25, 0.16],
        6: [0.35, 0.27, 0.21, 0.17],
        7: [0.32, 0.28, 0.23, 0.17],
    }

    rng = random.Random(20261220)
    all_28k_items = []
    duplicate_probes = []
    for seat_no in range(1, 8):
        for v_idx in range(1, 4001):
            cand_idx = rng.choices([1, 2, 3, 4], weights=seat_weights[seat_no], k=1)[0]
            item = {
                "seat_code": f"SEAT-{seat_no}",
                "voter_ref": f"VOT-S{seat_no}-{v_idx:04d}",
                "candidate_idx": cand_idx,
            }
            all_28k_items.append(item)
            if v_idx <= 50:
                duplicate_probes.append(
                    {
                        "seat_code": f"SEAT-{seat_no}",
                        "voter_ref": f"VOT-S{seat_no}-{v_idx:04d}",
                        "candidate_idx": (cand_idx % 4) + 1,
                    }
                )

    # First 350 items (50/seat) for unbatched single-voter HTTP latency test
    phase1_items = [all_28k_items[s * 4000 + i] for s in range(7) for i in range(50)]
    phase1_keys = {(x["seat_code"], x["voter_ref"]) for x in phase1_items}
    remaining_items = [x for x in all_28k_items if (x["seat_code"], x["voter_ref"]) not in phase1_keys]
    rng.shuffle(phase1_items)
    rng.shuffle(remaining_items)

    # Batch remaining 27,650 voters into 100-voter atomic HTTP cohort transactions (277 HTTP requests)
    batch_payloads = [{"items": remaining_items[i : i + 100]} for i in range(0, len(remaining_items), 100)]

    print("[2/5] Phase 1: Single-voter unbatched HTTP load (350 requests = 50/seat x 7, concurrency=20)...", flush=True)
    p1_procs = launch_workers(bench_url, [18431], pool_size=10, max_overflow=20)
    try:
        phase1_metrics = asyncio.run(
            run_http_load(["http://127.0.0.1:18431"], "/sim-select", phase1_items, concurrency=20, votes_per_req=1)
        )
    finally:
        stop_workers(p1_procs)
    print(f"      Phase 1 complete: {phase1_metrics['throughput_rps']} req/s, p50={phase1_metrics['p50_ms']}ms, p95={phase1_metrics['p95_ms']}ms", flush=True)

    print("[3/5] Phase 2: Completing all remaining 27,650 voters across 2 workers + 350 duplicate HTTP checks...", flush=True)
    p2_procs = launch_workers(bench_url, [18432, 18433], pool_size=15, max_overflow=15)
    try:
        urls = ["http://127.0.0.1:18432", "http://127.0.0.1:18433"]
        phase2_metrics = asyncio.run(
            run_http_load(urls, "/sim-batch", batch_payloads, concurrency=16, votes_per_req=100)
        )
        phase2_metrics["voters_processed"] = len(remaining_items)
        phase2_metrics["voter_throughput_vps"] = round(len(remaining_items) / phase2_metrics["duration_seconds"], 1)
        dup_metrics = asyncio.run(
            run_http_load(urls, "/sim-select", duplicate_probes, concurrency=20, votes_per_req=1)
        )
    finally:
        stop_workers(p2_procs)

    print(
        f"      Phase 2 complete: {len(remaining_items):,} voters committed in {phase2_metrics['duration_seconds']}s "
        f"({phase2_metrics['voter_throughput_vps']} voters/s, duplicates_blocked={dup_metrics['status_409_duplicates_blocked']}/350)",
        flush=True,
    )

    print("[4/5] Reconciling exact PostgreSQL tallies across all 7 seats & 28 candidates...", flush=True)
    bench_dsn = f"host={pg_host} port={pg_port} user={pg_user} password={pg_pass} dbname=dbes_sim_bench"
    db_counts: dict[str, dict[int, int]] = {f"SEAT-{s}": {1: 0, 2: 0, 3: 0, 4: 0} for s in range(1, 8)}
    with psycopg.connect(bench_dsn) as conn:
        total_voters_db = conn.execute("SELECT COUNT(*) FROM sim_bench_voters").fetchone()[0]
        total_ballots_db = conn.execute("SELECT COUNT(*) FROM sim_bench_selections").fetchone()[0]
        grouped = conn.execute(
            "SELECT seat_code, candidate_idx, COUNT(*) FROM sim_bench_selections GROUP BY seat_code, candidate_idx"
        ).fetchall()
        for sc, c_idx, cnt in grouped:
            db_counts[sc][int(c_idx)] = int(cnt)

    assert total_voters_db == 28000, f"Expected 28000 voters, got {total_voters_db}"
    assert total_ballots_db == 28000, f"Expected 28000 selections, got {total_ballots_db}"

    print("[5/5] Syncing verified 28K counts & telemetry into dbes_demo and writing reports...", flush=True)
    demo_url = f"postgresql+psycopg://{pg_user}:{pg_pass}@{pg_host}:{pg_port}/{env_vals.get('DBES_POSTGRES_DB', 'dbes_demo')}"
    os.environ["DBES_DATABASE_URL"] = demo_url

    from app.config import get_settings  # noqa: E402
    get_settings.cache_clear()
    from app.simulations.models import SimulationScenario  # noqa: E402
    from app.simulations.router import _sync_tally_run  # noqa: E402
    from app.simulations.service import SIM_SCENARIO_CODE, build_tally_summary_from_counts  # noqa: E402

    demo_eng = create_engine(demo_url, future=True)
    DemoSession = sessionmaker(bind=demo_eng, autocommit=False, autoflush=False, expire_on_commit=False)

    per_seat_summary = []
    live_counts_by_uuid: dict[str, dict[str, int]] = {}
    with DemoSession() as db:
        scenario = db.execute(
            select(SimulationScenario).where(SimulationScenario.code == SIM_SCENARIO_CODE)
        ).scalar_one()

        for seat in scenario.seat_definitions:
            sc = seat["post_code"]
            cand_counts_map: dict[str, int] = {}
            cand_report_rows = []
            for cand in sorted(seat["candidates"], key=lambda x: x["ballot_serial_demo"]):
                serial = int(cand["ballot_serial_demo"])
                val = db_counts[sc][serial]
                cand_counts_map[cand["candidate_id"]] = val
                cand_report_rows.append(
                    {
                        "candidate_id": cand["candidate_id"],
                        "serial": serial,
                        "name": cand["display_name_en"],
                        "votes_simulated": val,
                        "share_percent": round((val / 4000.0) * 100.0, 2),
                    }
                )
            live_counts_by_uuid[sc] = cand_counts_map
            winner = max(cand_report_rows, key=lambda r: r["votes_simulated"])
            per_seat_summary.append(
                {
                    "seat_no": seat["seat_no"],
                    "seat_code": sc,
                    "title_en": seat["post_title_en"],
                    "title_hi": seat["post_title_hi"],
                    "voters_simulated": sum(db_counts[sc].values()),
                    "winner_name": winner["name"],
                    "winner_votes": winner["votes_simulated"],
                    "candidates": cand_report_rows,
                }
            )

        benchmark_payload = {
            "status": "verified_passed",
            "ran_at": datetime.now(timezone.utc).isoformat(),
            "database_isolated": "dbes_sim_bench",
            "seats_count": 7,
            "candidates_per_seat": 4,
            "total_candidates": 28,
            "voters_per_seat": 4000,
            "total_voters_configured": int(total_voters_db),
            "total_selections_recorded": int(total_ballots_db),
            "all_seats_exact_4000": all(sum(db_counts[f"SEAT-{s}"].values()) == 4000 for s in range(1, 8)),
            "duplicate_probes_sent": len(duplicate_probes),
            "duplicates_blocked_db": dup_metrics["status_409_duplicates_blocked"],
            "phase1_single_worker": phase1_metrics,
            "phase2_multi_worker_28k": phase2_metrics,
            "per_seat_winners": [
                {
                    "seat_code": r["seat_code"],
                    "title_en": r["title_en"],
                    "voters_simulated": r["voters_simulated"],
                    "winner_name": r["winner_name"],
                    "winner_votes": r["winner_votes"],
                }
                for r in per_seat_summary
            ],
            "verdict_en": (
                f"PostgreSQL ('dbes_sim_bench') recorded and reconciled all {total_ballots_db:,} simulated votes "
                f"(4,000/seat x 7 seats, {dup_metrics['status_409_duplicates_blocked']}/{len(duplicate_probes)} duplicates rejected). "
                f"Single-voter HTTP baseline sustained {phase1_metrics['throughput_rps']} req/s (p95={phase1_metrics['p95_ms']}ms); "
                f"2-worker batched cohort execution processed {phase2_metrics['voters_processed']:,} voters in "
                f"{phase2_metrics['duration_seconds']}s ({phase2_metrics['voter_throughput_vps']} voters/s). "
                "Production 4,000-concurrent-user events should run behind Nginx + Gunicorn/Uvicorn multi-workers + PgBouncer (never single laptop Wi-Fi)."
            ),
            "verdict_hi": (
                f"पृथक PostgreSQL ('dbes_sim_bench') ने सभी {total_ballots_db:,} सिमुलेटेड मत "
                f"(4,000/सीट x 7 सीटें, {dup_metrics['status_409_duplicates_blocked']}/{len(duplicate_probes)} डुप्लिकेट अवरुद्ध) सफलतापूर्वक प्रोसेस किए।"
            ),
        }

        scenario.live_tally_counts = live_counts_by_uuid
        flag_modified(scenario, "live_tally_counts")
        scenario.benchmark_summary = benchmark_payload
        flag_modified(scenario, "benchmark_summary")
        tally_summary = build_tally_summary_from_counts(
            scenario.seat_definitions, live_counts_by_uuid, scenario.voters_per_seat
        )
        _sync_tally_run(
            db,
            scenario,
            tally_summary,
            note=(
                f"Verified 28,000-voter isolated benchmark passed ({phase2_metrics['voter_throughput_vps']} voters/s batched, "
                f"{phase1_metrics['throughput_rps']} req/s single-voter HTTP, {dup_metrics['status_409_duplicates_blocked']} duplicate collisions blocked)."
            ),
        )
        db.commit()
    demo_eng.dispose()

    doc_dir = ROOT / "documentation"
    doc_dir.mkdir(parents=True, exist_ok=True)
    report_obj = {**benchmark_payload, "per_seat_breakdown": per_seat_summary}
    (doc_dir / "SIMULATION_28K_BENCHMARK_REPORT.json").write_text(
        json.dumps(report_obj, indent=2), encoding="utf-8"
    )

    md_lines = [
        "# DBES 7-Seat x 4-Candidate x 28,000-Voter Simulation & Load Benchmark Report",
        "",
        "> **Scope Notice:** Executed strictly in the isolated `dbes_sim_bench` database using fictional voter IDs (`VOT-S1-0001`..`VOT-S7-4000`). Live legally binding online ballot casting remains **disabled** in DBES (`DBES_ALLOW_LIVE_VOTING=false`).",
        "",
        f"- **Timestamp (UTC):** `{benchmark_payload['ran_at']}`",
        "- **Seats Simulated:** `7` (`4` standing candidates per seat = `28` candidates total)",
        f"- **Simulated Voters Created:** `{total_voters_db:,}` (`4,000` distinct voters per seat)",
        f"- **Total Votes Recorded & Reconciled:** `{total_ballots_db:,}` (`all_seats_exact_4000={benchmark_payload['all_seats_exact_4000']}`)",
        f"- **Duplicate Voter Constraint Checks:** `{dup_metrics['status_409_duplicates_blocked']} / {len(duplicate_probes)}` rejected (`HTTP 409` via PostgreSQL `UNIQUE(seat_code, voter_ref)`)",
        "",
        "## Server Throughput & Latency Metrics",
        "",
        "| Profile | Workers / Pool | Requests | Voters Committed | Duration (s) | Throughput | p50 (ms) | p95 (ms) | Errors |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
        (
            f"| Phase 1: Single-Voter Unbatched HTTP | 1 worker (`pool=10+20`) | {phase1_metrics['requests_total']:,} | "
            f"{phase1_metrics['voters_processed']:,} | {phase1_metrics['duration_seconds']} | {phase1_metrics['throughput_rps']} req/s | "
            f"{phase1_metrics['p50_ms']} | {phase1_metrics['p95_ms']} | {phase1_metrics['network_errors']} |"
        ),
        (
            f"| Phase 2: 2-Worker Cohort HTTP (Full 28K) | 2 workers (`pool=15+15`/worker) | {phase2_metrics['requests_total']:,} | "
            f"{phase2_metrics['voters_processed']:,} | {phase2_metrics['duration_seconds']} | {phase2_metrics['voter_throughput_vps']} voters/s | "
            f"{phase2_metrics['p50_ms']} | {phase2_metrics['p95_ms']} | {phase2_metrics['network_errors']} |"
        ),
        "",
        "## Per-Seat Tally Results (4,000 Simulated Voters per Seat)",
        "",
        "| Seat | Total Simulated | Leading Candidate | C1 Votes | C2 Votes | C3 Votes | C4 Votes |",
        "| --- | ---: | --- | ---: | ---: | ---: | ---: |",
    ]
    for s in per_seat_summary:
        c = s["candidates"]
        md_lines.append(
            f"| {s['title_en']} | {s['voters_simulated']:,} | {s['winner_name']} ({s['winner_votes']:,}) | "
            f"{c[0]['votes_simulated']:,} | {c[1]['votes_simulated']:,} | {c[2]['votes_simulated']:,} | {c[3]['votes_simulated']:,} |"
        )
    (doc_dir / "SIMULATION_28K_BENCHMARK_REPORT.md").write_text("\n".join(md_lines) + "\n", encoding="utf-8")
    print("Benchmark report written to D:\\DBES\\documentation\\SIMULATION_28K_BENCHMARK_REPORT.md", flush=True)


if __name__ == "__main__":
    main()
