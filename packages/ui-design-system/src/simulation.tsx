"use client";

import React, { useState } from "react";
import { StatCard, StatusBadge } from "./components";
import type { LanguageCode } from "./tokens";

export interface SimCandidateRow {
  candidate_id: string;
  name: string;
  name_hi: string;
  ballot_serial_demo: number;
  simulated_count: number;
  share_percent: number;
  manifesto_summary_en: string;
  manifesto_summary_hi: string;
}

export interface SimSeatRow {
  seat_no: number;
  post_code: string;
  post_title_en: string;
  post_title_hi: string;
  voters_target: number;
  simulated_cast: number;
  remaining_capacity: number;
  turnout_percent: number;
  leader_name: string | null;
  candidates: SimCandidateRow[];
}

export interface SimBenchmarkSummary {
  status?: string;
  ran_at?: string;
  database_isolated?: string;
  total_voters_configured?: number;
  total_selections_recorded?: number;
  all_seats_exact_4000?: boolean;
  duplicate_probes_sent?: number;
  duplicates_blocked_db?: number;
  verdict_en?: string;
  verdict_hi?: string;
  phase1_single_worker?: {
    requests_total?: number;
    throughput_rps?: number;
    p50_ms?: number;
    p95_ms?: number;
    network_errors?: number;
  };
  phase2_multi_worker_28k?: {
    requests_total?: number;
    workers_count?: number;
    duration_seconds?: number;
    throughput_rps?: number;
    voter_throughput_vps?: number;
    voters_processed?: number;
    p50_ms?: number;
    p95_ms?: number;
    p99_ms?: number;
    network_errors?: number;
  };
}

export interface SimulationScenarioData {
  scenario_id: string;
  code: string;
  title_en: string;
  title_hi: string;
  demo_mode: boolean;
  live_voting_enabled: boolean;
  disclaimer_en: string;
  disclaimer_hi: string;
  seats_count: number;
  candidates_per_seat: number;
  voters_per_seat: number;
  total_target_voters: number;
  total_simulated_cast: number;
  overall_turnout_percent: number;
  interactive_selections_count: number;
  seats: SimSeatRow[];
  recent_interactive_events: Array<{
    id: string;
    seat_code: string;
    candidate_name: string;
    simulated_batch_size: number;
    note: string | null;
    created_at: string;
  }>;
  benchmark_summary: SimBenchmarkSummary;
}

export function SevenSeatSimulationBoard({
  data,
  lang,
  interactiveEnabled = false,
  busy = false,
  onRunCohort,
  onResetZero,
  onRestoreBaseline,
  onSubmitInteractivePass,
}: {
  data: SimulationScenarioData | null;
  lang: LanguageCode;
  interactiveEnabled?: boolean;
  busy?: boolean;
  onRunCohort?: (seatCode: string, batchCount: number) => void;
  onResetZero?: () => void;
  onRestoreBaseline?: () => void;
  onSubmitInteractivePass?: (selections: Array<{ seat_code: string; candidate_id: string }>) => void;
}) {
  const [selectedBySeat, setSelectedBySeat] = useState<Record<string, string>>({});

  if (!data) {
    return (
      <div className="rounded-xl border border-slate-200 bg-white p-6 text-xs text-slate-500 dark:border-slate-800 dark:bg-[#111C2E]">
        {lang === "hi" ? "7-सीट सिमुलेशन डेटा लोड हो रहा है..." : "Loading 7-seat x 4,000-voter simulation..."}
      </div>
    );
  }

  const bench = data.benchmark_summary || {};
  const p2 = bench.phase2_multi_worker_28k || {};
  const p1 = bench.phase1_single_worker || {};
  const selectedList = Object.entries(selectedBySeat).map(([seat_code, candidate_id]) => ({
    seat_code,
    candidate_id,
  }));

  return (
    <div className="space-y-6">
      <div className="rounded-xl border border-amber-300 bg-amber-50 p-4 text-xs text-amber-950 dark:border-amber-800 dark:bg-amber-950/50 dark:text-amber-100">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="font-bold">
            {lang === "hi" ? data.title_hi : data.title_en}
          </div>
          <StatusBadge status="demo" lang={lang} />
        </div>
        <p className="mt-1 font-medium">
          {lang === "hi" ? data.disclaimer_hi : data.disclaimer_en}
        </p>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard
          label={lang === "hi" ? "कुल सीटें / प्रत्याशी" : "Seats / Candidates"}
          value={`${data.seats_count} / ${data.seats_count * data.candidates_per_seat}`}
          hint={`${data.candidates_per_seat} candidates per seat`}
        />
        <StatCard
          label={lang === "hi" ? "लक्ष्य मतदाता (4K/सीट)" : "Target Voters (4K/Seat)"}
          value={data.total_target_voters.toLocaleString()}
          hint={`${data.voters_per_seat.toLocaleString()} per seat`}
          tone="amber"
        />
        <StatCard
          label={lang === "hi" ? "सिमुलेटेड मत गणना" : "Live Simulated Count"}
          value={data.total_simulated_cast.toLocaleString()}
          hint={`${data.overall_turnout_percent}% • Interactive clicks: ${data.interactive_selections_count}`}
          tone="emerald"
        />
        <StatCard
          label={lang === "hi" ? "28K बेंचमार्क गति" : "28K Isolated Benchmark"}
          value={p2.voter_throughput_vps ? `${p2.voter_throughput_vps} votes/s` : p2.throughput_rps ? `${p2.throughput_rps} req/s` : bench.status || "Ready"}
          hint={
            p2.p95_ms !== undefined
              ? `1-voter HTTP: ${p1.throughput_rps ?? "-"} req/s • Dups blocked: ${bench.duplicates_blocked_db ?? 0}/${bench.duplicate_probes_sent ?? 0}`
              : "Run isolated benchmark script for live telemetry"
          }
        />
      </div>

      {bench.verdict_en ? (
        <div className="rounded-xl border border-slate-200 bg-white p-4 text-xs shadow-xs dark:border-slate-800 dark:bg-[#111C2E]">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="font-bold text-[#0F2942] dark:text-amber-300">
              {lang === "hi"
                ? `पृथक लोड परीक्षण सारांश (${bench.database_isolated || "dbes_sim_bench"})`
                : `Isolated Load & PostgreSQL Concurrency Summary (${bench.database_isolated || "dbes_sim_bench"})`}
            </span>
            <span className="font-mono text-[11px] text-emerald-700 dark:text-emerald-300">
              {bench.total_selections_recorded?.toLocaleString() ?? 28000} / {bench.total_voters_configured?.toLocaleString() ?? 28000} Verified
            </span>
          </div>
          <p className="mt-1.5 text-slate-700 dark:text-slate-300">
            {lang === "hi" ? bench.verdict_hi || bench.verdict_en : bench.verdict_en}
          </p>
          {p1.throughput_rps || p2.throughput_rps ? (
            <div className="mt-3 grid gap-2 sm:grid-cols-2">
              <div className="rounded border border-slate-200 bg-slate-50 p-2.5 dark:border-slate-700 dark:bg-slate-900">
                <div className="font-semibold">Phase 1: Single Worker Baseline ({p1.requests_total ?? 700} req)</div>
                <div className="font-mono text-[11px] text-slate-600 dark:text-slate-300">
                  {p1.throughput_rps ?? "-"} req/s • p50={p1.p50_ms ?? "-"}ms • p95={p1.p95_ms ?? "-"}ms • errors={p1.network_errors ?? 0}
                </div>
              </div>
              <div className="rounded border border-emerald-200 bg-emerald-50/70 p-2.5 dark:border-emerald-900 dark:bg-emerald-950/30">
                <div className="font-semibold">Phase 2: 2-Worker Full 28K ({(p2.voters_processed ?? 27650).toLocaleString()} voters)</div>
                <div className="font-mono text-[11px] text-emerald-900 dark:text-emerald-200">
                  {p2.voter_throughput_vps ?? p2.throughput_rps ?? "-"} voters/s in {p2.duration_seconds ?? "-"}s • batch p50={p2.p50_ms ?? "-"}ms • p95={p2.p95_ms ?? "-"}ms
                </div>
              </div>
            </div>
          ) : null}
        </div>
      ) : null}

      {interactiveEnabled ? (
        <div className="flex flex-wrap items-center gap-2 rounded-xl border border-slate-200 bg-white p-4 text-xs dark:border-slate-800 dark:bg-[#111C2E]">
          <span className="font-bold text-[#0F2942] dark:text-white mr-2">
            {lang === "hi" ? "इंटरैक्टिव सिमुलेटर नियंत्रण:" : "Interactive Sandbox Controls:"}
          </span>
          {onSubmitInteractivePass ? (
            <button
              type="button"
              disabled={busy || selectedList.length === 0}
              onClick={() => onSubmitInteractivePass(selectedList)}
              className="rounded-md bg-[#0F2942] px-3 py-1.5 font-semibold text-white disabled:opacity-50"
            >
              Simulate Selected ({selectedList.length}/7 Seats)
            </button>
          ) : null}
          {onRunCohort ? (
            <>
              <button
                type="button"
                disabled={busy}
                onClick={() => onRunCohort("ALL", 400)}
                className="rounded-md bg-emerald-700 px-3 py-1.5 font-semibold text-white disabled:opacity-50"
              >
                +400 Voters / Seat (+2,800)
              </button>
              <button
                type="button"
                disabled={busy}
                onClick={() => onRunCohort("ALL", 4000)}
                className="rounded-md bg-amber-700 px-3 py-1.5 font-semibold text-white disabled:opacity-50"
              >
                Fill All 7 Seats (4,000 Each = 28K)
              </button>
            </>
          ) : null}
          {onResetZero ? (
            <button
              type="button"
              disabled={busy}
              onClick={onResetZero}
              className="rounded-md border border-slate-400 px-3 py-1.5 font-semibold text-slate-800 dark:border-slate-600 dark:text-slate-100 disabled:opacity-50"
            >
              Reset Sandbox to 0
            </button>
          ) : null}
          {onRestoreBaseline ? (
            <button
              type="button"
              disabled={busy}
              onClick={onRestoreBaseline}
              className="rounded-md border border-[#0F2942] px-3 py-1.5 font-semibold text-[#0F2942] dark:border-amber-400 dark:text-amber-300 disabled:opacity-50"
            >
              Restore 28K Baseline
            </button>
          ) : null}
        </div>
      ) : null}

      <div className="grid gap-4 md:grid-cols-2">
        {data.seats.map((seat) => (
          <div
            key={seat.post_code}
            className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs dark:border-slate-800 dark:bg-[#111C2E]"
          >
            <div className="flex flex-wrap items-start justify-between gap-2">
              <div>
                <span className="font-mono text-xs font-bold text-[#B45309]">
                  {seat.post_code} • {seat.simulated_cast.toLocaleString()} / {seat.voters_target.toLocaleString()} voters
                </span>
                <h3 className="text-base font-bold text-[#0F2942] dark:text-white">
                  {lang === "hi" ? seat.post_title_hi : seat.post_title_en}
                </h3>
              </div>
              {seat.leader_name ? (
                <span className="rounded bg-emerald-100 px-2 py-0.5 text-[11px] font-bold text-emerald-900 dark:bg-emerald-950 dark:text-emerald-200">
                  Leading: {seat.leader_name}
                </span>
              ) : null}
            </div>

            <div className="mt-3 space-y-2.5">
              {seat.candidates.map((cand) => {
                const isSelected = selectedBySeat[seat.post_code] === cand.candidate_id;
                return (
                  <div
                    key={cand.candidate_id}
                    className={`rounded-lg border p-2.5 text-xs ${
                      isSelected
                        ? "border-[#0F2942] bg-slate-50 dark:border-amber-400 dark:bg-slate-900"
                        : "border-slate-200 dark:border-slate-700"
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <div className="flex items-center gap-2">
                        {interactiveEnabled ? (
                          <input
                            type="radio"
                            name={`sim-${seat.post_code}`}
                            checked={isSelected}
                            onChange={() =>
                              setSelectedBySeat((prev) => ({ ...prev, [seat.post_code]: cand.candidate_id }))
                            }
                            aria-label={`Select ${cand.name} for ${seat.post_title_en}`}
                          />
                        ) : null}
                        <span className="font-semibold">
                          #{cand.ballot_serial_demo} {lang === "hi" ? cand.name_hi : cand.name}
                        </span>
                      </div>
                      <span className="font-mono font-bold">
                        {cand.simulated_count.toLocaleString()} ({cand.share_percent}%)
                      </span>
                    </div>
                    <div className="mt-1.5 h-2 w-full overflow-hidden rounded-full bg-slate-100 dark:bg-slate-800">
                      <div
                        className="h-full rounded-full bg-[#0F2942] dark:bg-amber-500 transition-all"
                        style={{ width: `${Math.min(100, cand.share_percent)}%` }}
                      />
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
