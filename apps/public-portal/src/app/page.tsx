"use client";

import React, { useCallback, useEffect, useState } from "react";
import {
  PortalShell,
  SevenSeatSimulationBoard,
  StatCard,
  StatusBadge,
  dbesFetch,
  hasConfiguredBackend,
  tCommon,
  type LanguageCode,
  type SimulationScenarioData,
} from "@dbes/ui-design-system";
import {
  SHOWCASE_CANDIDATES,
  SHOWCASE_ELECTIONS,
  SHOWCASE_JURISDICTIONS,
  SHOWCASE_NOTICES,
  SHOWCASE_RESULTS,
  SHOWCASE_ROLL_GBA,
  SHOWCASE_SIMULATION,
} from "@/lib/demo-showcase";

interface PublicJurisdiction {
  id: string;
  code: string;
  name_en: string;
  name_hi: string;
  description_en: string;
  description_hi: string;
  elections_count: number;
  approved_candidates_count: number;
  approved_roll_count: number;
  public_roll_publication_allowed: boolean;
}

interface PublicElection {
  id: string;
  code: string;
  jurisdiction_code: string;
  jurisdiction_name_en: string;
  jurisdiction_name_hi: string;
  title_en: string;
  title_hi: string;
  description_en: string;
  description_hi: string;
  election_year: number;
  status: string;
  schedule_events: Array<{ stage_en: string; stage_hi: string; date: string }>;
}

interface PublicCandidate {
  id: string;
  jurisdiction_code: string;
  election_code: string;
  post_code: string;
  post_title_en: string;
  post_title_hi: string;
  display_name_en: string;
  display_name_hi: string;
  ballot_serial_demo: number | null;
  manifesto_summary_en: string;
  manifesto_summary_hi: string;
}

interface PublicNotice {
  id: string;
  jurisdiction_code: string;
  notice_number: string;
  notice_type: string;
  title_en: string;
  title_hi: string;
  body_en: string;
  body_hi: string;
  attachment_demo_name: string | null;
  published_at: string;
}

interface PublicResult {
  id: string;
  jurisdiction_code: string;
  jurisdiction_name_en: string;
  jurisdiction_name_hi: string;
  election_code: string;
  election_title_en: string;
  election_title_hi: string;
  election_year: number;
  status: string;
  result_summary: {
    eligible_roll_total_demo?: number;
    simulated_turnout_count?: number;
    simulated_turnout_percent?: number;
    posts?: Array<{
      post_title_en: string;
      post_title_hi: string;
      candidates: Array<{ name: string; simulated_count: number }>;
    }>;
  };
  disclaimer_en: string;
  disclaimer_hi: string;
  published_at: string;
}

export default function PublicPortalPage() {
  const [lang, setLang] = useState<LanguageCode>("en");
  const [darkMode, setDarkMode] = useState(false);
  const [activeTab, setActiveTab] = useState("home");
  const [jurFilter, setJurFilter] = useState("");
  const [searchTerm, setSearchTerm] = useState("");

  const [jurisdictions, setJurisdictions] = useState<PublicJurisdiction[]>([]);
  const [elections, setElections] = useState<PublicElection[]>([]);
  const [candidates, setCandidates] = useState<PublicCandidate[]>([]);
  const [selectedCandidate, setSelectedCandidate] = useState<PublicCandidate | null>(null);
  const [notices, setNotices] = useState<PublicNotice[]>([]);
  const [results, setResults] = useState<PublicResult[]>([]);
  const [simulationData, setSimulationData] = useState<SimulationScenarioData | null>(null);

  const [selectedRollElecId, setSelectedRollElecId] = useState<string>("");
  const [rollSearch, setRollSearch] = useState("");
  const [rollPage, setRollPage] = useState(1);
  const [lastSyncedAt, setLastSyncedAt] = useState<string | null>(null);
  const [dataMode, setDataMode] = useState<"loading" | "live" | "showcase">("loading");
  const [syncError, setSyncError] = useState<string | null>(null);
  const [rollData, setRollData] = useState<{
    roll_published: boolean;
    approved_count: number;
    total?: number;
    page?: number;
    page_size?: number;
    total_pages?: number;
    privacy_notice_en?: string;
    privacy_notice_hi?: string;
    items: Array<{
      roll_serial_number: string;
      public_display_name: string;
      masked_enrollment_ref: string;
      eligibility_state: string;
    }>;
  } | null>(null);

  const applyShowcaseRoll = useCallback((elecId: string, q: string, page: number) => {
    const elec = SHOWCASE_ELECTIONS.find((e) => e.id === elecId) ?? SHOWCASE_ELECTIONS[0];
    if (elec.jurisdiction_code === "BCUP") {
      setRollData({
        roll_published: false,
        approved_count: 1,
        privacy_notice_en:
          "Per jurisdiction ruleset, individual roll entries are restricted and not publicly published; only verified aggregate counts are displayed.",
        privacy_notice_hi:
          "क्षेत्राधिकार नियमों के अनुसार, व्यक्तिगत मतदाता सूची प्रविष्टियाँ सार्वजनिक रूप से प्रकाशित नहीं हैं।",
        items: [],
        total: 0,
        page: 1,
        page_size: 25,
        total_pages: 1,
      });
      return;
    }
    const term = q.trim().toLowerCase();
    const filtered = term
      ? SHOWCASE_ROLL_GBA.filter(
          (r) =>
            r.public_display_name.toLowerCase().includes(term) ||
            r.roll_serial_number.toLowerCase().includes(term)
        )
      : SHOWCASE_ROLL_GBA;
    const totalPages = Math.max(1, Math.ceil(filtered.length / 25));
    const safePage = Math.min(page, totalPages);
    setRollData({
      roll_published: true,
      approved_count: SHOWCASE_ROLL_GBA.length,
      items: filtered.slice((safePage - 1) * 25, safePage * 25),
      total: filtered.length,
      page: safePage,
      page_size: 25,
      total_pages: totalPages,
    });
  }, []);

  const applyShowcase = useCallback(() => {
    const jFilter = jurFilter.toUpperCase();
    const term = searchTerm.trim().toLowerCase();
    setJurisdictions(SHOWCASE_JURISDICTIONS);
    const elecs = jFilter
      ? SHOWCASE_ELECTIONS.filter((e) => e.jurisdiction_code === jFilter)
      : SHOWCASE_ELECTIONS;
    setElections(elecs);
    setCandidates(
      SHOWCASE_CANDIDATES.filter((c) => {
        if (jFilter && c.jurisdiction_code !== jFilter) return false;
        if (!term) return true;
        return (
          c.display_name_en.toLowerCase().includes(term) ||
          c.post_title_en.toLowerCase().includes(term) ||
          c.manifesto_summary_en.toLowerCase().includes(term)
        );
      })
    );
    setNotices(
      SHOWCASE_NOTICES.filter((n) => {
        if (jFilter && n.jurisdiction_code !== jFilter) return false;
        if (!term) return true;
        return n.title_en.toLowerCase().includes(term) || n.notice_number.toLowerCase().includes(term);
      })
    );
    setResults(jFilter ? SHOWCASE_RESULTS.filter((r) => r.jurisdiction_code === jFilter) : SHOWCASE_RESULTS);
    setSimulationData(SHOWCASE_SIMULATION);
    const targetElec =
      elecs.some((e) => e.id === selectedRollElecId) ? selectedRollElecId : elecs[0]?.id || "elec-gba-2026";
    if (!selectedRollElecId || !elecs.some((e) => e.id === selectedRollElecId)) {
      setSelectedRollElecId(targetElec);
    }
    applyShowcaseRoll(targetElec, rollSearch, rollPage);
    setDataMode("showcase");
    setSyncError(null);
    setLastSyncedAt("Showcase");
  }, [jurFilter, searchTerm, selectedRollElecId, rollSearch, rollPage, applyShowcaseRoll]);

  const loadPublic = useCallback(async () => {
    if (!hasConfiguredBackend()) {
      applyShowcase();
      return;
    }
    const jurParam = jurFilter ? `?jurisdiction_code=${jurFilter}` : "";
    try {
      const [ov, elecs, cands, nots, ress, sim] = await Promise.all([
        dbesFetch<{ jurisdictions: PublicJurisdiction[] }>("/public/overview"),
        dbesFetch<PublicElection[]>(`/public/elections${jurParam}`),
        dbesFetch<PublicCandidate[]>(
          `/public/candidates${jurParam}${searchTerm ? `${jurParam ? "&" : "?"}search=${encodeURIComponent(searchTerm)}` : ""}`
        ),
        dbesFetch<{ items: PublicNotice[] }>(
          `/public/notices${jurParam}${searchTerm ? `${jurParam ? "&" : "?"}search=${encodeURIComponent(searchTerm)}` : ""}`
        ),
        dbesFetch<PublicResult[]>(`/public/results${jurParam}`),
        dbesFetch<SimulationScenarioData>("/simulations/7-seats").catch(() => null),
      ]);
      setJurisdictions(ov.jurisdictions);
      setElections(elecs);
      setCandidates(cands);
      setNotices(nots.items);
      setResults(ress);
      setSimulationData(sim);
      const activeRollElec = selectedRollElecId || elecs[0]?.id || "";
      if (elecs.length > 0 && !selectedRollElecId) {
        setSelectedRollElecId(elecs[0].id);
      }
      if (activeRollElec) {
        const q = new URLSearchParams({ page: String(rollPage), page_size: "25" });
        if (rollSearch) q.set("search", rollSearch);
        dbesFetch<typeof rollData>(`/public/voter-roll/${activeRollElec}?${q.toString()}`)
          .then(setRollData)
          .catch(() => {});
      }
      setDataMode("live");
      setSyncError(null);
      setLastSyncedAt(new Date().toLocaleTimeString("en-IN", { hour12: false }));
    } catch (err) {
      applyShowcase();
      setSyncError((err as Error).message);
    }
  }, [jurFilter, searchTerm, selectedRollElecId, rollSearch, rollPage, applyShowcase]);

  useEffect(() => {
    loadPublic().catch(() => {});
    if (!hasConfiguredBackend()) return;
    const timer = setInterval(() => {
      loadPublic().catch(() => {});
    }, 12000);
    return () => clearInterval(timer);
  }, [loadPublic]);

  useEffect(() => {
    if (!selectedRollElecId) return;
    if (dataMode === "showcase" || !hasConfiguredBackend()) {
      applyShowcaseRoll(selectedRollElecId, rollSearch, rollPage);
      return;
    }
    const q = new URLSearchParams({ page: String(rollPage), page_size: "25" });
    if (rollSearch) q.set("search", rollSearch);
    dbesFetch<typeof rollData>(`/public/voter-roll/${selectedRollElecId}?${q.toString()}`)
      .then(setRollData)
      .catch(() => {});
  }, [selectedRollElecId, rollSearch, rollPage, dataMode, applyShowcaseRoll]);

  function downloadNoticeDemo(notice: PublicNotice) {
    const content = [
      "DIGITAL BAR ELECTION SYSTEM (DBES) - PUBLIC NOTICE (FICTIONAL DEMO)",
      `Notice No: ${notice.notice_number}`,
      `Jurisdiction: ${notice.jurisdiction_code}`,
      `Title (EN): ${notice.title_en}`,
      `Title (HI): ${notice.title_hi}`,
      "",
      notice.body_en,
      "",
      notice.body_hi,
    ].join("\n");
    const blob = new Blob([content], { type: "text/plain;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${notice.notice_number.replaceAll("/", "_")}.txt`;
    a.click();
    URL.revokeObjectURL(url);
  }

  const navItems = [
    { id: "home", labelEn: "Public Home", labelHi: "मुख्य पृष्ठ" },
    { id: "schedule", labelEn: "Schedule & Calendar", labelHi: "निर्वाचन कार्यक्रम" },
    { id: "candidates", labelEn: "Candidate Directory", labelHi: "प्रत्याशी निर्देशिका" },
    { id: "voter_roll", labelEn: "Authorized Voter Roll", labelHi: "अधिकृत मतदाता सूची" },
    { id: "simulation", labelEn: "7-Seat Simulation (28K)", labelHi: "7-सीट सिमुलेशन (28K)" },
    { id: "results", labelEn: "Results & Archive", labelHi: "परिणाम एवं अभिलेख" },
    { id: "notices", labelEn: "Notices & Downloads", labelHi: "सूचनाएँ एवं डाउनलोड" },
  ];

  return (
    <PortalShell
      portal="public"
      portalBadge={lang === "hi" ? "सार्वजनिक सूचना पोर्टल" : "Public Information Portal"}
      lang={lang}
      onToggleLang={() => setLang((l) => (l === "en" ? "hi" : "en"))}
      darkMode={darkMode}
      onToggleTheme={() => setDarkMode((d) => !d)}
      navItems={navItems}
      activeTab={activeTab}
      onSelectTab={setActiveTab}
      onRefresh={() => loadPublic().catch(() => {})}
      lastSyncedAt={lastSyncedAt}
      headerRight={
        <select
          aria-label="Filter by jurisdiction"
          value={jurFilter}
          onChange={(e) => setJurFilter(e.target.value)}
          className="rounded-md border border-slate-500 bg-slate-800 px-2.5 py-1.5 text-xs font-semibold text-white"
        >
          <option value="">{lang === "hi" ? "सभी क्षेत्राधिकार (GBA & BCUP)" : "All Jurisdictions (GBA & BCUP)"}</option>
          <option value="GBA">Ghaziabad Bar Association (GBA)</option>
          <option value="BCUP">Bar Council of Uttar Pradesh (BCUP)</option>
        </select>
      }
    >
      {dataMode === "showcase" ? (
        <div
          role="status"
          className="mb-4 rounded-lg border border-sky-300 bg-sky-50 px-4 py-2.5 text-xs text-sky-950 dark:border-sky-800 dark:bg-sky-950/50 dark:text-sky-100"
        >
          <strong>
            {lang === "hi" ? "क्लाउड शोकेस मोड:" : "Cloud Showcase Mode:"}
          </strong>{" "}
          {lang === "hi"
            ? "इस सार्वजनिक HTTPS साइट पर केवल काल्पनिक प्रदर्शन स्नैपशॉट दिखाया जा रहा है (कोई वास्तविक मतदाता डेटा नहीं)। लाइव बैकएंड सिंक हेतु NEXT_PUBLIC_DBES_API_URL सेट करें।"
            : "Displaying a fictional static showcase snapshot (zero real voter data exposed). Connect an authorized HTTPS FastAPI backend via NEXT_PUBLIC_DBES_API_URL for live PostgreSQL sync."}
          {syncError ? <span className="ml-2 font-mono opacity-80">({syncError})</span> : null}
        </div>
      ) : null}

      {activeTab === "home" ? (
        <div className="space-y-6">
          <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs dark:border-slate-800 dark:bg-[#111C2E]">
            <h1 className="text-xl font-bold text-[#0F2942] dark:text-white sm:text-2xl">
              {lang === "hi"
                ? "डिजिटल बार निर्वाचन प्रणाली — सार्वजनिक पारदर्शिता पोर्टल"
                : "Digital Bar Election System — Public Information & Transparency Portal"}
            </h1>
            <p className="mt-2 max-w-3xl text-sm text-slate-600 dark:text-slate-300">
              {lang === "hi"
                ? "यह पोर्टल गाज़ियाबाद बार एसोसिएशन एवं उत्तर प्रदेश बार काउंसिल के काल्पनिक प्रदर्शन चुनाव कार्यक्रम, स्वीकृत प्रत्याशी निर्देशिका, नियम-आधारित मतदाता सूची तथा प्रमाणित परिणाम कार्यप्रवाह को प्रदर्शित करता है। निजी दस्तावेज़ और गोपनीय शिकायतें कभी सार्वजनिक नहीं की जातीं।"
                : "Official public facade displaying fictional demonstration schedules, approved candidate directories, ruleset-governed voter roll extracts, and certified result workflows for Ghaziabad Bar Association and Bar Council of Uttar Pradesh. Private advocate documents, contact details, and confidential complaints are never exposed."}
            </p>
          </div>

          <div className="grid gap-5 md:grid-cols-2">
            {jurisdictions.map((j) => (
              <div
                key={j.id}
                className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs dark:border-slate-800 dark:bg-[#111C2E]"
              >
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <span className="rounded bg-[#0F2942] px-2 py-0.5 text-xs font-bold text-white">{j.code}</span>
                    <h2 className="mt-2 text-lg font-bold">{lang === "hi" ? j.name_hi : j.name_en}</h2>
                    <p className="mt-1 text-xs text-slate-600 dark:text-slate-300">
                      {lang === "hi" ? j.description_hi : j.description_en}
                    </p>
                  </div>
                </div>
                <div className="mt-4 grid grid-cols-3 gap-3 text-center">
                  <StatCard label={lang === "hi" ? "निर्वाचन" : "Elections"} value={j.elections_count} />
                  <StatCard
                    label={lang === "hi" ? "प्रत्याशी" : "Candidates"}
                    value={j.approved_candidates_count}
                    tone="emerald"
                  />
                  <StatCard
                    label={lang === "hi" ? "स्वीकृत मतदाता" : "Roll Verified"}
                    value={j.approved_roll_count}
                    tone="amber"
                  />
                </div>
              </div>
            ))}
          </div>
        </div>
      ) : null}

      {activeTab === "schedule" ? (
        <div className="space-y-4">
          {elections.map((el) => (
            <div key={el.id} className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-[#111C2E]">
              <div className="flex flex-wrap items-start justify-between gap-2">
                <div>
                  <span className="font-mono text-xs font-semibold text-[#B45309]">{el.jurisdiction_code} • {el.code}</span>
                  <h2 className="text-lg font-bold">{lang === "hi" ? el.title_hi : el.title_en}</h2>
                  <p className="mt-1 text-xs text-slate-600 dark:text-slate-300">
                    {lang === "hi" ? el.description_hi : el.description_en}
                  </p>
                </div>
                <StatusBadge status={el.status} lang={lang} />
              </div>
              <div className="mt-4 grid gap-2 sm:grid-cols-2 lg:grid-cols-4">
                {el.schedule_events.map((ev, idx) => (
                  <div key={idx} className="rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs dark:border-slate-700 dark:bg-slate-900">
                    <div className="font-mono font-bold text-[#0F2942] dark:text-amber-400">{ev.date}</div>
                    <div className="mt-1 font-semibold">{lang === "hi" ? ev.stage_hi : ev.stage_en}</div>
                  </div>
                ))}
              </div>
            </div>
          ))}
        </div>
      ) : null}

      {activeTab === "candidates" ? (
        <div className="space-y-4">
          <input
            type="search"
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            placeholder={lang === "hi" ? "प्रत्याशी या पद खोजें..." : "Search approved candidates or posts..."}
            className="w-full max-w-md rounded-md border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-900"
          />
          <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
            {candidates.map((c) => (
              <div key={c.id} className="flex flex-col justify-between rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-[#111C2E]">
                <div>
                  <div className="flex items-center justify-between gap-2 text-xs">
                    <span className="rounded bg-slate-100 px-2 py-0.5 font-bold text-slate-800 dark:bg-slate-800 dark:text-slate-100">
                      {c.jurisdiction_code} • #{c.ballot_serial_demo ?? "-"}
                    </span>
                    <StatusBadge status="approved" lang={lang} />
                  </div>
                  <h3 className="mt-2 text-base font-bold text-[#0F2942] dark:text-white">
                    {lang === "hi" ? c.display_name_hi : c.display_name_en}
                  </h3>
                  <div className="text-xs font-semibold text-[#B45309]">
                    {lang === "hi" ? c.post_title_hi : c.post_title_en}
                  </div>
                  <p className="mt-2 text-xs text-slate-600 dark:text-slate-300">
                    {lang === "hi" ? c.manifesto_summary_hi : c.manifesto_summary_en}
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() => setSelectedCandidate(c)}
                  className="mt-4 self-start text-xs font-semibold text-[#0F2942] underline dark:text-amber-400"
                >
                  {lang === "hi" ? "विवरण देखें" : "View Candidate Profile"}
                </button>
              </div>
            ))}
          </div>
          {selectedCandidate ? (
            <div className="rounded-xl border-2 border-[#0F2942] bg-white p-5 dark:border-amber-500 dark:bg-[#111C2E]">
              <div className="flex justify-between">
                <h3 className="text-lg font-bold">
                  {lang === "hi" ? selectedCandidate.display_name_hi : selectedCandidate.display_name_en}
                </h3>
                <button type="button" onClick={() => setSelectedCandidate(null)} className="text-sm font-bold">
                  ✕
                </button>
              </div>
              <p className="mt-1 text-xs font-semibold text-[#B45309]">
                {selectedCandidate.jurisdiction_code} •{" "}
                {lang === "hi" ? selectedCandidate.post_title_hi : selectedCandidate.post_title_en}
              </p>
              <p className="mt-3 text-sm text-slate-700 dark:text-slate-200">
                {lang === "hi" ? selectedCandidate.manifesto_summary_hi : selectedCandidate.manifesto_summary_en}
              </p>
            </div>
          ) : null}
        </div>
      ) : null}

      {activeTab === "voter_roll" ? (
        <div className="space-y-4">
          <div className="flex flex-wrap gap-3">
            <select
              aria-label="Select election for voter roll"
              value={selectedRollElecId}
              onChange={(e) => {
                setSelectedRollElecId(e.target.value);
                setRollPage(1);
              }}
              className="rounded-md border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-900"
            >
              {elections.map((el) => (
                <option key={el.id} value={el.id}>
                  {el.jurisdiction_code} — {el.title_en}
                </option>
              ))}
            </select>
            <input
              type="search"
              value={rollSearch}
              onChange={(e) => {
                setRollSearch(e.target.value);
                setRollPage(1);
              }}
              placeholder={lang === "hi" ? "मतदाता नाम या क्रमांक खोजें..." : "Search roll serial or advocate name..."}
              className="flex-1 rounded-md border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-900"
            />
          </div>

          {elections.find((el) => el.id === selectedRollElecId)?.code === "GBA-2026-27-BLOCKS" ? (
            <div className="flex flex-wrap items-center gap-2 text-xs">
              {[
                { label: "All Imported (3,430)", q: "" },
                { label: "Chamber 1–1130 (2,811)", q: "GBA26-M-" },
                { label: "C Block (76)", q: "GBA26-C-" },
                { label: "D Block (62)", q: "GBA26-D-" },
                { label: "E Block (150)", q: "GBA26-E-" },
                { label: "CBI Block (114)", q: "GBA26-CBI-" },
                { label: "NB Block (217)", q: "GBA26-NB-" },
              ].map((b) => {
                const active = rollSearch === b.q;
                return (
                  <button
                    key={b.label}
                    type="button"
                    onClick={() => {
                      setRollSearch(b.q);
                      setRollPage(1);
                    }}
                    className={`rounded-full px-3 py-1 font-semibold transition ${
                      active
                        ? "bg-[#0F2942] text-white dark:bg-amber-500 dark:text-slate-950"
                        : "border border-slate-300 bg-white text-slate-700 hover:bg-slate-100 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200"
                    }`}
                  >
                    {b.label}
                  </button>
                );
              })}
            </div>
          ) : null}

          {rollData ? (
            !rollData.roll_published ? (
              <div className="rounded-xl border border-amber-300 bg-amber-50 p-5 text-sm text-amber-950 dark:border-amber-800 dark:bg-amber-950/50 dark:text-amber-100">
                <div className="font-bold">
                  {lang === "hi" ? rollData.privacy_notice_hi : rollData.privacy_notice_en}
                </div>
                <div className="mt-2 text-xs">
                  Verified Roll Aggregate Count: <strong>{rollData.approved_count}</strong>
                </div>
              </div>
            ) : (
              <div className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-[#111C2E]">
                <div className="mb-3 flex flex-wrap items-center justify-between gap-2 text-xs text-slate-500">
                  <span>
                    Authorized Public Roll Extract (Masked Enrollment References Only — Zero Private Contact Info)
                  </span>
                  <span className="font-mono font-semibold text-slate-700 dark:text-slate-200">
                    Showing {rollData.items.length} of {(rollData.total ?? rollData.approved_count).toLocaleString()} matching (Total approved: {rollData.approved_count.toLocaleString()})
                  </span>
                </div>
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs">
                    <thead className="border-b border-slate-200 text-slate-500 dark:border-slate-700">
                      <tr>
                        <th className="py-2 pr-4">Roll Serial</th>
                        <th className="py-2 pr-4">Advocate Display Name</th>
                        <th className="py-2 pr-4">Masked Enrollment Ref</th>
                        <th className="py-2">Status</th>
                      </tr>
                    </thead>
                    <tbody>
                      {rollData.items.map((r) => (
                        <tr key={r.roll_serial_number} className="border-b border-slate-100 dark:border-slate-800">
                          <td className="py-2 pr-4 font-mono font-semibold">{r.roll_serial_number}</td>
                          <td className="py-2 pr-4">{r.public_display_name}</td>
                          <td className="py-2 pr-4 font-mono">{r.masked_enrollment_ref}</td>
                          <td className="py-2">
                            <StatusBadge status={r.eligibility_state} lang={lang} />
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                {(rollData.total_pages ?? 1) > 1 ? (
                  <div className="mt-4 flex flex-wrap items-center justify-between gap-2 border-t border-slate-200 pt-3 text-xs dark:border-slate-700">
                    <span className="font-mono text-slate-600 dark:text-slate-300">
                      Page {rollData.page ?? rollPage} of {rollData.total_pages}
                    </span>
                    <div className="flex items-center gap-2">
                      <button
                        type="button"
                        disabled={(rollData.page ?? rollPage) <= 1}
                        onClick={() => setRollPage((p) => Math.max(1, p - 1))}
                        className="rounded border border-slate-300 px-3 py-1 font-semibold disabled:opacity-40 dark:border-slate-700"
                      >
                        Prev
                      </button>
                      <button
                        type="button"
                        disabled={(rollData.page ?? rollPage) >= (rollData.total_pages ?? 1)}
                        onClick={() => setRollPage((p) => Math.min(rollData.total_pages ?? 1, p + 1))}
                        className="rounded bg-[#0F2942] px-3 py-1 font-semibold text-white disabled:opacity-40"
                      >
                        Next
                      </button>
                    </div>
                  </div>
                ) : null}
              </div>
            )
          ) : null}
        </div>
      ) : null}

      {activeTab === "simulation" ? (
        <SevenSeatSimulationBoard data={simulationData} lang={lang} interactiveEnabled={false} />
      ) : null}

      {activeTab === "results" ? (
        <div className="space-y-4">
          {results.map((res) => (
            <div key={res.id} className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-[#111C2E]">
              <div className="flex flex-wrap items-start justify-between gap-2">
                <div>
                  <span className="font-mono text-xs font-semibold text-[#B45309]">
                    {res.jurisdiction_code} • {res.election_year}
                  </span>
                  <h2 className="text-lg font-bold">
                    {lang === "hi" ? res.election_title_hi : res.election_title_en}
                  </h2>
                  <p className="mt-1 text-xs font-medium text-amber-800 dark:text-amber-300">
                    {lang === "hi" ? res.disclaimer_hi : res.disclaimer_en}
                  </p>
                </div>
                <StatusBadge status={res.status} lang={lang} />
              </div>

              <div className="mt-4 grid gap-3 sm:grid-cols-3">
                <StatCard
                  label="Demo Roll Total"
                  value={res.result_summary.eligible_roll_total_demo ?? 0}
                />
                <StatCard
                  label="Simulated Turnout Count"
                  value={res.result_summary.simulated_turnout_count ?? 0}
                  tone="amber"
                />
                <StatCard
                  label="Simulated Turnout %"
                  value={`${res.result_summary.simulated_turnout_percent ?? 0}%`}
                  tone="emerald"
                />
              </div>

              {res.result_summary.posts ? (
                <div className="mt-4 space-y-2">
                  {res.result_summary.posts.map((p, idx) => (
                    <div key={idx} className="rounded border border-slate-200 p-3 text-xs dark:border-slate-700">
                      <div className="font-bold">{lang === "hi" ? p.post_title_hi : p.post_title_en}</div>
                      <ul className="mt-1.5 space-y-1">
                        {p.candidates.map((c, j) => (
                          <li key={j} className="flex justify-between">
                            <span>{c.name}</span>
                            <span className="font-mono font-bold">{c.simulated_count} (Demo)</span>
                          </li>
                        ))}
                      </ul>
                    </div>
                  ))}
                </div>
              ) : null}
            </div>
          ))}
        </div>
      ) : null}

      {activeTab === "notices" ? (
        <div className="space-y-4">
          <input
            type="search"
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            placeholder={lang === "hi" ? "सूचना संख्या या शीर्षक खोजें..." : "Search official notices..."}
            className="w-full max-w-md rounded-md border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-900"
          />
          <div className="space-y-3">
            {notices.map((n) => (
              <div key={n.id} className="rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-[#111C2E]">
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div>
                    <div className="font-mono text-xs text-slate-500">
                      {n.jurisdiction_code} • {n.notice_number} • {n.notice_type}
                    </div>
                    <h3 className="text-base font-bold">{lang === "hi" ? n.title_hi : n.title_en}</h3>
                    <p className="mt-1 text-xs text-slate-600 dark:text-slate-300">
                      {lang === "hi" ? n.body_hi : n.body_en}
                    </p>
                  </div>
                  <button
                    type="button"
                    onClick={() => downloadNoticeDemo(n)}
                    className="rounded-md bg-[#0F2942] px-3 py-1.5 text-xs font-semibold text-white hover:bg-[#1E3A5F]"
                  >
                    {lang === "hi" ? "सूचना डाउनलोड करें" : "Download Notice"}
                  </button>
                </div>
              </div>
            ))}
            {notices.length === 0 ? <p className="text-xs text-slate-500">{tCommon(lang, "noRecords")}</p> : null}
          </div>
        </div>
      ) : null}
    </PortalShell>
  );
}
