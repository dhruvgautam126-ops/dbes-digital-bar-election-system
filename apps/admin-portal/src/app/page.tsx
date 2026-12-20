"use client";

import React, { useCallback, useEffect, useMemo, useState } from "react";
import {
  ApiClientError,
  DbesCrestSvg,
  PortalShell,
  SevenSeatSimulationBoard,
  StatCard,
  StatusBadge,
  dbesFetch,
  getApiBaseUrl,
  tCommon,
  type LanguageCode,
  type SimulationScenarioData,
} from "@dbes/ui-design-system";

interface AuthUser {
  id: string;
  email: string;
  full_name: string;
  roles: Array<{
    role_code: string;
    jurisdiction_id: string | null;
    jurisdiction_code: string | null;
    jurisdiction_name_en: string | null;
  }>;
  permissions: string[];
}

export default function AdminPortalPage() {
  const [lang, setLang] = useState<LanguageCode>("en");
  const [darkMode, setDarkMode] = useState(false);
  const [activeTab, setActiveTab] = useState("overview");

  const [token, setToken] = useState<string | null>(null);
  const [user, setUser] = useState<AuthUser | null>(null);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [totpCode, setTotpCode] = useState("");
  const [challengeToken, setChallengeToken] = useState<string | null>(null);
  const [authError, setAuthError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [banner, setBanner] = useState<string | null>(null);
  const [lastSyncedAt, setLastSyncedAt] = useState<string | null>(null);

  const [jurisdictions, setJurisdictions] = useState<Array<{ id: string; code: string; name_en: string }>>([]);
  const [selectedJurId, setSelectedJurId] = useState<string>("");

  const [health, setHealth] = useState<{
    database_ok: boolean;
    database_status: string;
    audit_chain: { valid: boolean; total_events: number; reason: string; latest_hash: string };
    counts: Record<string, number>;
    latest_backup: { backup_label: string; status: string; checksum_sha256: string } | null;
  } | null>(null);
  const [backups, setBackups] = useState<
    Array<{ id: string; backup_label: string; storage_location: string; checksum_sha256: string; status: string; size_bytes: number }>
  >([]);
  const [elections, setElections] = useState<
    Array<{ id: string; code: string; title_en: string; status: string; election_year: number; jurisdiction_id: string }>
  >([]);
  const [reconciliation, setReconciliation] = useState<{
    election_code: string;
    roll_total: number;
    roll_approved: number;
    open_objections: number;
    open_complaints: number;
    reconciliation_ready: boolean;
  } | null>(null);
  const [usersList, setUsersList] = useState<
    Array<{
      id: string;
      email: string;
      full_name: string;
      mfa_enabled: boolean;
      roles: Array<{ assignment_id: string; role_code: string; jurisdiction_code: string }>;
    }>
  >([]);
  const [officers, setOfficers] = useState<
    Array<{ id: string; user_name: string; officer_code: string; jurisdiction_code: string; designation_en: string; is_active: boolean }>
  >([]);
  const [complaints, setComplaints] = useState<
    Array<{
      id: string;
      tracking_code: string;
      category: string;
      title: string;
      description: string;
      status: string;
      internal_notes_restricted: string | null;
    }>
  >([]);
  const [corrections, setCorrections] = useState<
    Array<{
      id: string;
      target_table: string;
      field_name: string;
      previous_value: Record<string, unknown>;
      corrected_value: Record<string, unknown>;
      reason: string;
      evidence_reference: string;
      requesting_officer_id: string;
      status: string;
    }>
  >([]);
  const [tallyRuns, setTallyRuns] = useState<
    Array<{ id: string; election_id: string; run_label: string; run_mode: string; discrepancy_count: number; aggregate_summary: Record<string, unknown> }>
  >([]);
  const [certResults, setCertResults] = useState<
    Array<{
      id: string;
      election_id: string;
      tally_run_id: string;
      status: string;
      disclaimer_en: string;
      prepared_by_officer_id: string;
      verified_by_officer_id: string | null;
      certified_by_admin_id: string | null;
    }>
  >([]);
  const [auditEvents, setAuditEvents] = useState<
    Array<{
      id: string;
      sequence_no: number;
      action: string;
      target_type: string;
      actor_role_snapshot: string;
      event_hash: string;
      created_at: string;
    }>
  >([]);
  const [securityEvents, setSecurityEvents] = useState<
    Array<{
      id: string;
      event_type: string;
      severity: string;
      ip_address: string | null;
      details: Record<string, unknown>;
      resolved: boolean;
      created_at: string;
    }>
  >([]);
  const [simulationData, setSimulationData] = useState<SimulationScenarioData | null>(null);

  // Forms
  const [newElecCode, setNewElecCode] = useState("");
  const [newElecTitle, setNewElecTitle] = useState("");
  const [newNoticeTitle, setNewNoticeTitle] = useState("");
  const [newNoticeBody, setNewNoticeBody] = useState("");
  const [corrTargetId, setCorrTargetId] = useState("");
  const [corrPrevVal, setCorrPrevVal] = useState("Ghaziabad");
  const [corrNewVal, setCorrNewVal] = useState("Ghaziabad (Chamber Sector Demo)");
  const [corrReason, setCorrReason] = useState("");
  const [corrEvidence, setCorrEvidence] = useState("");

  const isGlobal = useMemo(
    () => Boolean(user?.roles.some((r) => r.role_code === "super_admin" || r.role_code === "global_auditor")),
    [user]
  );

  const loadAll = useCallback(
    async (authToken: string, jurId: string) => {
      const jurQ = jurId ? `?jurisdiction_id=${jurId}` : "";
      const [jurs, h, bks, elecs, aud, sec] = await Promise.all([
        dbesFetch<Array<{ id: string; code: string; name_en: string }>>("/jurisdictions/"),
        dbesFetch<typeof health>("/admin/system-health", { token: authToken }),
        dbesFetch<typeof backups>("/admin/backups", { token: authToken }),
        dbesFetch<typeof elections>(`/elections/${jurQ}`, { token: authToken }),
        dbesFetch<{ items: typeof auditEvents }>(`/audit/events${jurQ}${jurQ ? "&" : "?"}page_size=30`, {
          token: authToken,
        }),
        dbesFetch<{ items: typeof securityEvents }>(
          `/audit/security-events${jurQ}${jurQ ? "&" : "?"}page_size=30`,
          { token: authToken }
        ),
      ]);
      setJurisdictions(jurs);
      setHealth(h);
      setBackups(bks);
      setElections(elecs);
      setAuditEvents(aud.items);
      setSecurityEvents(sec.items);

      if (elecs.length > 0) {
        const rec = await dbesFetch<typeof reconciliation>(`/admin/reconciliation/${elecs[0].id}`, {
          token: authToken,
        }).catch(() => null);
        setReconciliation(rec);
      }

      if (user?.permissions.includes("users:read")) {
        const [us, offs] = await Promise.all([
          dbesFetch<{ items: typeof usersList }>(`/users/${jurQ}${jurQ ? "&" : "?"}page_size=40`, { token: authToken }),
          dbesFetch<typeof officers>(`/users/officers${jurQ}`, { token: authToken }),
        ]);
        setUsersList(us.items);
        setOfficers(offs);
      }

      if (user?.permissions.includes("complaints:oversight")) {
        const comps = await dbesFetch<typeof complaints>(`/complaints/${jurQ}`, { token: authToken });
        setComplaints(comps);
      }

      if (user?.permissions.includes("admin:corrections")) {
        const corrs = await dbesFetch<typeof corrections>(`/admin/corrections${jurQ}`, { token: authToken });
        setCorrections(corrs);
      }

      if (user?.permissions.includes("results:read")) {
        const [runs, certs] = await Promise.all([
          dbesFetch<typeof tallyRuns>(`/results/tally-runs${jurQ}`, { token: authToken }),
          dbesFetch<typeof certResults>(`/results/certified${jurQ}`, { token: authToken }),
        ]);
        setTallyRuns(runs);
        setCertResults(certs);
      }
      const sim = await dbesFetch<SimulationScenarioData>("/simulations/7-seats").catch(() => null);
      setSimulationData(sim);
      setLastSyncedAt(new Date().toLocaleTimeString("en-IN", { hour12: false }));
    },
    [user]
  );

  useEffect(() => {
    if (token && user) {
      loadAll(token, selectedJurId).catch((err) => setBanner((err as Error).message));
      const timer = setInterval(() => {
        loadAll(token, selectedJurId).catch(() => {});
      }, 12000);
      return () => clearInterval(timer);
    }
  }, [token, user, selectedJurId, loadAll]);

  async function handleLogin(e: React.FormEvent) {
    e.preventDefault();
    setAuthError(null);
    setBusy(true);
    try {
      const resp = await dbesFetch<{
        access_token: string | null;
        mfa_required: boolean;
        challenge_token: string | null;
        user: AuthUser | null;
      }>("/auth/login", {
        method: "POST",
        body: JSON.stringify({ email, password, totp_code: totpCode.trim() || null }),
      });
      if (resp.mfa_required && resp.challenge_token) {
        setChallengeToken(resp.challenge_token);
        return;
      }
      if (!resp.access_token || !resp.user) throw new Error("Authentication failed.");
      if (!resp.user.permissions.includes("audit:read")) {
        throw new Error("Access denied: requires Administrator or Auditor authorization.");
      }
      setToken(resp.access_token);
      setUser(resp.user);
      const firstJur = resp.user.roles.find((r) => r.jurisdiction_id)?.jurisdiction_id || "";
      setSelectedJurId(firstJur);
    } catch (err) {
      setAuthError(err instanceof ApiClientError ? err.message : (err as Error).message);
    } finally {
      setBusy(false);
    }
  }

  async function handleMfaVerify(e: React.FormEvent) {
    e.preventDefault();
    if (!challengeToken) return;
    setAuthError(null);
    setBusy(true);
    try {
      const resp = await dbesFetch<{ access_token: string; user: AuthUser }>("/auth/mfa/verify", {
        method: "POST",
        body: JSON.stringify({ challenge_token: challengeToken, totp_code: totpCode.trim() }),
      });
      if (!resp.user.permissions.includes("audit:read")) {
        throw new Error("Access denied: requires Administrator or Auditor role.");
      }
      setToken(resp.access_token);
      setUser(resp.user);
      setChallengeToken(null);
      const firstJur = resp.user.roles.find((r) => r.jurisdiction_id)?.jurisdiction_id || "";
      setSelectedJurId(firstJur);
    } catch (err) {
      setAuthError(err instanceof ApiClientError ? err.message : (err as Error).message);
    } finally {
      setBusy(false);
    }
  }

  async function handleSignOut() {
    if (token) await dbesFetch("/auth/logout", { method: "POST", token }).catch(() => {});
    setToken(null);
    setUser(null);
    setChallengeToken(null);
    setTotpCode("");
  }

  async function handleVerifyChain() {
    if (!token) return;
    const res = await dbesFetch<{ valid: boolean; total_events: number; reason: string; latest_hash: string }>(
      "/audit/verify-chain",
      { token }
    );
    setBanner(
      res.valid
        ? `Audit Chain VERIFIED: ${res.total_events} unbroken hash-chained events (latest: ${res.latest_hash.slice(0, 14)}...).`
        : `Audit Chain ALERT: ${res.reason}`
    );
  }

  async function handleCreateElection(e: React.FormEvent) {
    e.preventDefault();
    if (!token) return;
    const jurId = selectedJurId || jurisdictions[0]?.id;
    if (!jurId) return;
    try {
      await dbesFetch("/elections/", {
        method: "POST",
        token,
        body: JSON.stringify({
          jurisdiction_id: jurId,
          code: newElecCode,
          title_en: newElecTitle,
          title_hi: `${newElecTitle} (डेमो)`,
          description_en: "Administrative demonstration election created via DBES Admin Portal.",
          description_hi: "डीबीईएस एडमिन पोर्टल के माध्यम से बनाया गया प्रदर्शन निर्वाचन।",
          election_year: 2026,
          status: "announced",
        }),
      });
      setNewElecCode("");
      setNewElecTitle("");
      setBanner("Election created and logged to immutable audit trail.");
      await loadAll(token, selectedJurId);
    } catch (err) {
      setBanner((err as Error).message);
    }
  }

  async function handlePublishNotice(e: React.FormEvent) {
    e.preventDefault();
    if (!token || elections.length === 0) return;
    try {
      await dbesFetch(`/elections/${elections[0].id}/notices`, {
        method: "POST",
        token,
        body: JSON.stringify({
          notice_number: `DBES/NOT/${Date.now().toString().slice(-6)}`,
          notice_type: "announcement",
          title_en: newNoticeTitle,
          title_hi: `${newNoticeTitle} (सूचना)`,
          body_en: newNoticeBody,
          body_hi: newNoticeBody,
          is_published: true,
        }),
      });
      setNewNoticeTitle("");
      setNewNoticeBody("");
      setBanner("Bilingual notice published to DBES Public Portal.");
    } catch (err) {
      setBanner((err as Error).message);
    }
  }

  async function handleSubmitCorrection(e: React.FormEvent) {
    e.preventDefault();
    if (!token) return;
    const jurId = selectedJurId || jurisdictions[0]?.id;
    try {
      await dbesFetch("/admin/corrections", {
        method: "POST",
        token,
        body: JSON.stringify({
          jurisdiction_id: jurId,
          target_table: "advocates",
          target_id: corrTargetId,
          field_name: "practice_city",
          previous_value: { value: corrPrevVal },
          corrected_value: { value: corrNewVal },
          reason: corrReason,
          evidence_reference: corrEvidence,
        }),
      });
      setCorrReason("");
      setCorrEvidence("");
      setBanner("Correction request submitted (requires approval by a different officer).");
      await loadAll(token, selectedJurId);
    } catch (err) {
      setBanner((err as Error).message);
    }
  }

  async function handleDecideCorrection(id: string, decision: "approved" | "rejected") {
    if (!token) return;
    try {
      await dbesFetch(`/admin/corrections/${id}/decide`, {
        method: "POST",
        token,
        body: JSON.stringify({
          decision,
          approval_comment: `Dual-officer review marked ${decision}.`,
        }),
      });
      setBanner(`Correction ${decision} while preserving original value in audit history.`);
      await loadAll(token, selectedJurId);
    } catch (err) {
      setBanner((err as Error).message);
    }
  }

  async function handleTriageComplaint(id: string, newStatus: "investigating" | "resolved") {
    if (!token) return;
    await dbesFetch(`/complaints/${id}/triage`, {
      method: "PATCH",
      token,
      body: JSON.stringify({
        status: newStatus,
        resolution_note: `Admin oversight moved complaint to ${newStatus}.`,
      }),
    });
    await loadAll(token, selectedJurId);
  }

  async function handleResultAction(resultId: string, action: "verify" | "certify" | "publish") {
    if (!token) return;
    try {
      await dbesFetch(`/results/certified/${resultId}/${action}`, {
        method: "POST",
        token,
        body: JSON.stringify({ note: `Admin workflow step: ${action} (Fictional Demo Only)` }),
      });
      setBanner(`Result workflow transitioned via ${action}.`);
      await loadAll(token, selectedJurId);
    } catch (err) {
      setBanner((err as Error).message);
    }
  }

  async function handleInitiateDraftResult(run: { id: string; election_id: string; aggregate_summary: Record<string, unknown> }) {
    if (!token) return;
    try {
      await dbesFetch("/results/certified", {
        method: "POST",
        token,
        body: JSON.stringify({
          election_id: run.election_id,
          tally_run_id: run.id,
          result_summary: run.aggregate_summary,
        }),
      });
      setBanner("Draft result certification record created from fictional tally run.");
      await loadAll(token, selectedJurId);
    } catch (err) {
      setBanner((err as Error).message);
    }
  }

  async function handleSimulationAction(payload: Record<string, unknown>) {
    if (!token) return;
    setBusy(true);
    try {
      const resp = await dbesFetch<{ message_en: string; simulation: SimulationScenarioData }>(
        "/simulations/7-seats/interactive",
        { method: "POST", token, body: JSON.stringify(payload) }
      );
      setSimulationData(resp.simulation);
      setBanner(resp.message_en);
    } catch (err) {
      setBanner((err as Error).message);
    } finally {
      setBusy(false);
    }
  }

  async function handleDownloadAudit(kind: "csv" | "pdf") {
    if (!token) return;
    const jurQ = selectedJurId ? `?jurisdiction_id=${selectedJurId}` : "";
    const res = await fetch(`${getApiBaseUrl()}/reporting/audit.${kind}${jurQ}`, {
      headers: { Authorization: `Bearer ${token}` },
    });
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `dbes_audit_report.${kind}`;
    a.click();
    URL.revokeObjectURL(url);
  }

  const navItems = [
    { id: "overview", labelEn: "Health & Backups", labelHi: "स्वास्थ्य एवं बैकअप" },
    { id: "elections", labelEn: "Elections & Notices", labelHi: "निर्वाचन एवं सूचनाएँ" },
    { id: "officers", labelEn: "RBAC & Officers", labelHi: "भूमिकाएँ एवं अधिकारी" },
    { id: "oversight", labelEn: "Complaint Oversight", labelHi: "शिकायत पर्यवेक्षण" },
    { id: "corrections", labelEn: "Dual Corrections", labelHi: "द्वैध सुधार अनुरोध" },
    { id: "certification", labelEn: "Result Certification", labelHi: "परिणाम प्रमाणन (डेमो)" },
    { id: "simulation", labelEn: "7-Seat Simulation (28K)", labelHi: "7-सीट सिमुलेशन (28K)" },
    { id: "audit", labelEn: "Audit & Security", labelHi: "ऑडिट एवं सुरक्षा" },
  ];

  if (!token || !user) {
    return (
      <PortalShell
        portal="admin"
        portalBadge={lang === "hi" ? "प्रशासन व ऑडिट पोर्टल" : "Restricted Admin & Audit"}
        lang={lang}
        onToggleLang={() => setLang((l) => (l === "en" ? "hi" : "en"))}
        darkMode={darkMode}
        onToggleTheme={() => setDarkMode((d) => !d)}
        navItems={[{ id: "login", labelEn: "Administrator Sign In", labelHi: "प्रशासक लॉगिन" }]}
        activeTab="login"
        onSelectTab={() => {}}
      >
        <div className="mx-auto max-w-md rounded-xl border border-slate-200 bg-white p-6 shadow-sm dark:border-slate-800 dark:bg-[#111C2E]">
          <div className="flex items-center gap-3">
            <DbesCrestSvg />
            <div>
              <h1 className="text-lg font-bold text-[#0F2942] dark:text-white">
                {lang === "hi" ? "प्रशासन और ऑडिट लॉगिन" : "Audit & Administration Sign In"}
              </h1>
              <p className="text-xs text-slate-500">
                Separation of duties • Immutable hash-chained audit trail • MFA required
              </p>
            </div>
          </div>

          {authError ? (
            <div role="alert" className="mt-4 rounded border border-red-300 bg-red-50 p-3 text-xs font-medium text-red-900 dark:border-red-800 dark:bg-red-950/60 dark:text-red-200">
              {authError}
            </div>
          ) : null}

          {!challengeToken ? (
            <form onSubmit={handleLogin} className="mt-4 space-y-3">
              <div>
                <label className="block text-xs font-semibold">Administrator / Auditor Email</label>
                <input
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="admin.gba@dbes.demo"
                  className="mt-1 w-full rounded-md border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-900"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold">Password</label>
                <input
                  type="password"
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  className="mt-1 w-full rounded-md border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-900"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold">TOTP MFA Code (Optional before challenge)</label>
                <input
                  type="text"
                  maxLength={6}
                  value={totpCode}
                  onChange={(e) => setTotpCode(e.target.value)}
                  placeholder="6-digit code"
                  className="mt-1 w-full rounded-md border border-slate-300 px-3 py-2 font-mono text-sm dark:border-slate-700 dark:bg-slate-900"
                />
              </div>
              <button
                type="submit"
                disabled={busy}
                className="w-full rounded-md bg-[#0F2942] px-4 py-2 text-sm font-semibold text-white hover:bg-[#1E3A5F]"
              >
                {busy ? "Authenticating..." : tCommon(lang, "signIn")}
              </button>
              <p className="text-[11px] text-slate-500">
                Local dev passwords & TOTP secrets are generated locally in{" "}
                <code>D:\DBES\.runtime\LOCAL_DEMO_CREDENTIALS.txt</code>.
              </p>
            </form>
          ) : (
            <form onSubmit={handleMfaVerify} className="mt-4 space-y-3">
              <p className="text-xs">Enter 6-digit TOTP MFA code:</p>
              <input
                type="text"
                required
                maxLength={6}
                value={totpCode}
                onChange={(e) => setTotpCode(e.target.value)}
                className="w-full rounded-md border border-slate-300 px-3 py-2 text-center font-mono text-lg dark:border-slate-700 dark:bg-slate-900"
              />
              <button type="submit" className="w-full rounded-md bg-[#0F2942] px-4 py-2 text-sm font-semibold text-white">
                Verify MFA
              </button>
            </form>
          )}
        </div>
      </PortalShell>
    );
  }

  return (
    <PortalShell
      portal="admin"
      portalBadge={lang === "hi" ? "ऑडिट एवं प्रशासन" : "Audit & Administration"}
      lang={lang}
      onToggleLang={() => setLang((l) => (l === "en" ? "hi" : "en"))}
      darkMode={darkMode}
      onToggleTheme={() => setDarkMode((d) => !d)}
      navItems={navItems}
      activeTab={activeTab}
      onSelectTab={setActiveTab}
      userEmail={user.email}
      onSignOut={handleSignOut}
      onRefresh={() => loadAll(token, selectedJurId).catch(() => {})}
      lastSyncedAt={lastSyncedAt}
      headerRight={
        <select
          aria-label="Jurisdiction scope"
          value={selectedJurId}
          onChange={(e) => setSelectedJurId(e.target.value)}
          className="rounded-md border border-slate-500 bg-slate-800 px-2.5 py-1.5 text-xs font-semibold text-white"
        >
          {isGlobal ? <option value="">{tCommon(lang, "jurisdictionAll")}</option> : null}
          {jurisdictions
            .filter((j) => isGlobal || user.roles.some((r) => r.jurisdiction_id === j.id))
            .map((j) => (
              <option key={j.id} value={j.id}>
                {j.code} — {j.name_en}
              </option>
            ))}
        </select>
      }
    >
      {banner ? (
        <div className="mb-4 flex items-center justify-between rounded-md border border-amber-300 bg-amber-50 px-4 py-2.5 text-xs font-medium text-amber-950 dark:border-amber-800 dark:bg-amber-950/60 dark:text-amber-100">
          <span>{banner}</span>
          <button type="button" onClick={() => setBanner(null)} className="ml-3 font-bold">
            ✕
          </button>
        </div>
      ) : null}

      {activeTab === "overview" ? (
        <div className="space-y-6">
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <StatCard
              label="PostgreSQL Health"
              value={health?.database_ok ? "HEALTHY" : "CHECK"}
              hint={health?.database_status}
              tone={health?.database_ok ? "emerald" : "crimson"}
            />
            <StatCard
              label="Audit Hash Chain"
              value={health?.audit_chain.valid ? "INTACT" : "BROKEN"}
              hint={`${health?.audit_chain.total_events ?? 0} verified events`}
              tone={health?.audit_chain.valid ? "emerald" : "crimson"}
            />
            <StatCard
              label="Open Complaints"
              value={health?.counts.complaints_open ?? 0}
              tone="amber"
            />
            <StatCard
              label="Unresolved Security Alerts"
              value={health?.counts.security_events_unresolved ?? 0}
              tone={(health?.counts.security_events_unresolved ?? 0) > 0 ? "crimson" : "emerald"}
            />
          </div>

          {reconciliation ? (
            <div className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-[#111C2E]">
              <h2 className="text-base font-bold text-[#0F2942] dark:text-white">
                Reconciliation Summary — {reconciliation.election_code}
              </h2>
              <div className="mt-3 grid gap-3 sm:grid-cols-4 text-xs">
                <div className="rounded border border-slate-200 p-3 dark:border-slate-700">
                  <div className="text-slate-500">Roll Entries</div>
                  <div className="text-lg font-bold">{reconciliation.roll_total}</div>
                </div>
                <div className="rounded border border-slate-200 p-3 dark:border-slate-700">
                  <div className="text-slate-500">Approved Roll</div>
                  <div className="text-lg font-bold">{reconciliation.roll_approved}</div>
                </div>
                <div className="rounded border border-slate-200 p-3 dark:border-slate-700">
                  <div className="text-slate-500">Open Objections</div>
                  <div className="text-lg font-bold">{reconciliation.open_objections}</div>
                </div>
                <div className="rounded border border-slate-200 p-3 dark:border-slate-700">
                  <div className="text-slate-500">Reconciliation Ready</div>
                  <div className="text-lg font-bold">{reconciliation.reconciliation_ready ? "Yes" : "Pending"}</div>
                </div>
              </div>
            </div>
          ) : null}

          <div className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-[#111C2E]">
            <h2 className="text-base font-bold">Verified Database Backups ({backups.length})</h2>
            <div className="mt-3 space-y-2 text-xs">
              {backups.map((b) => (
                <div key={b.id} className="flex flex-wrap items-center justify-between gap-2 rounded border border-slate-200 px-3 py-2 dark:border-slate-700">
                  <div>
                    <span className="font-bold">{b.backup_label}</span> — <code>{b.storage_location}</code>
                    <div className="font-mono text-[10px] text-slate-500">SHA-256: {b.checksum_sha256}</div>
                  </div>
                  <StatusBadge status={b.status} lang={lang} />
                </div>
              ))}
            </div>
          </div>
        </div>
      ) : null}

      {activeTab === "elections" ? (
        <div className="grid gap-6 lg:grid-cols-2">
          <div className="space-y-4">
            <form onSubmit={handleCreateElection} className="space-y-3 rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-[#111C2E]">
              <h2 className="text-base font-bold">Create Demonstration Election</h2>
              <input
                type="text"
                required
                placeholder="Election Code (e.g. GBA-SPEC-2026)"
                value={newElecCode}
                onChange={(e) => setNewElecCode(e.target.value)}
                className="w-full rounded border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-900"
              />
              <input
                type="text"
                required
                placeholder="Election Title (English)"
                value={newElecTitle}
                onChange={(e) => setNewElecTitle(e.target.value)}
                className="w-full rounded border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-900"
              />
              <button type="submit" className="rounded bg-[#0F2942] px-4 py-2 text-sm font-semibold text-white">
                Create Election
              </button>
            </form>

            <form onSubmit={handlePublishNotice} className="space-y-3 rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-[#111C2E]">
              <h2 className="text-base font-bold">Publish Official Notice</h2>
              <input
                type="text"
                required
                placeholder="Notice Title"
                value={newNoticeTitle}
                onChange={(e) => setNewNoticeTitle(e.target.value)}
                className="w-full rounded border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-900"
              />
              <textarea
                required
                rows={3}
                placeholder="Notice Body"
                value={newNoticeBody}
                onChange={(e) => setNewNoticeBody(e.target.value)}
                className="w-full rounded border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-900"
              />
              <button type="submit" className="rounded bg-emerald-700 px-4 py-2 text-sm font-semibold text-white">
                Publish to DBES Public
              </button>
            </form>
          </div>

          <div className="space-y-3 rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-[#111C2E]">
            <h2 className="text-base font-bold">Configured Elections ({elections.length})</h2>
            {elections.map((el) => (
              <div key={el.id} className="rounded border border-slate-200 p-3 dark:border-slate-700">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <div className="text-sm font-bold">{el.title_en}</div>
                    <div className="font-mono text-xs text-slate-500">{el.code}</div>
                  </div>
                  <StatusBadge status={el.status} lang={lang} />
                </div>
              </div>
            ))}
          </div>
        </div>
      ) : null}

      {activeTab === "officers" ? (
        <div className="space-y-6">
          <div className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-[#111C2E]">
            <h2 className="text-base font-bold">Appointed Election Officers ({officers.length})</h2>
            <div className="mt-3 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
              {officers.map((o) => (
                <div key={o.id} className="rounded border border-slate-200 p-3 text-xs dark:border-slate-700">
                  <div className="font-bold">{o.user_name}</div>
                  <div className="text-slate-500">{o.designation_en}</div>
                  <div className="mt-1 font-mono text-[11px]">
                    {o.officer_code} • {o.jurisdiction_code}
                  </div>
                </div>
              ))}
            </div>
          </div>

          <div className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-[#111C2E]">
            <h2 className="text-base font-bold">Jurisdiction-Scoped RBAC Users ({usersList.length})</h2>
            <div className="mt-3 overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-slate-200 text-slate-500 dark:border-slate-700">
                  <tr>
                    <th className="py-2 pr-4">User</th>
                    <th className="py-2 pr-4">Email</th>
                    <th className="py-2 pr-4">MFA</th>
                    <th className="py-2">Scoped Roles</th>
                  </tr>
                </thead>
                <tbody>
                  {usersList.map((u) => (
                    <tr key={u.id} className="border-b border-slate-100 dark:border-slate-800">
                      <td className="py-2 pr-4 font-semibold">{u.full_name}</td>
                      <td className="py-2 pr-4 font-mono">{u.email}</td>
                      <td className="py-2 pr-4">{u.mfa_enabled ? "Enabled" : "Off"}</td>
                      <td className="py-2">
                        {u.roles.map((r) => `${r.role_code} (${r.jurisdiction_code})`).join(", ")}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      ) : null}

      {activeTab === "oversight" ? (
        <div className="space-y-3">
          {complaints.map((c) => (
            <div key={c.id} className="rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-[#111C2E]">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <div className="font-mono text-xs text-slate-500">{c.tracking_code} • {c.category}</div>
                  <div className="text-sm font-bold">{c.title}</div>
                  <p className="mt-1 text-xs text-slate-600 dark:text-slate-300">{c.description}</p>
                </div>
                <StatusBadge status={c.status} lang={lang} />
              </div>
              <div className="mt-3 flex gap-2">
                <button
                  type="button"
                  onClick={() => handleTriageComplaint(c.id, "investigating")}
                  className="rounded bg-blue-700 px-3 py-1 text-xs font-semibold text-white"
                >
                  Mark Investigating
                </button>
                <button
                  type="button"
                  onClick={() => handleTriageComplaint(c.id, "resolved")}
                  className="rounded bg-emerald-700 px-3 py-1 text-xs font-semibold text-white"
                >
                  Mark Resolved
                </button>
              </div>
            </div>
          ))}
        </div>
      ) : null}

      {activeTab === "corrections" ? (
        <div className="grid gap-6 lg:grid-cols-12">
          <form
            onSubmit={handleSubmitCorrection}
            className="space-y-3 rounded-xl border border-slate-200 bg-white p-5 lg:col-span-5 dark:border-slate-800 dark:bg-[#111C2E]"
          >
            <h2 className="text-base font-bold">Request Non-Destructive Correction</h2>
            <p className="text-xs text-slate-500">
              Original records are preserved. A separate approving officer is mandatory.
            </p>
            <input
              type="text"
              required
              placeholder="Target Record UUID"
              value={corrTargetId}
              onChange={(e) => setCorrTargetId(e.target.value)}
              className="w-full rounded border border-slate-300 px-3 py-2 font-mono text-xs dark:border-slate-700 dark:bg-slate-900"
            />
            <input
              type="text"
              required
              placeholder="Previous Value"
              value={corrPrevVal}
              onChange={(e) => setCorrPrevVal(e.target.value)}
              className="w-full rounded border border-slate-300 px-3 py-2 text-xs dark:border-slate-700 dark:bg-slate-900"
            />
            <input
              type="text"
              required
              placeholder="Corrected Value"
              value={corrNewVal}
              onChange={(e) => setCorrNewVal(e.target.value)}
              className="w-full rounded border border-slate-300 px-3 py-2 text-xs dark:border-slate-700 dark:bg-slate-900"
            />
            <input
              type="text"
              required
              placeholder="Reason (Min 8 chars)"
              value={corrReason}
              onChange={(e) => setCorrReason(e.target.value)}
              className="w-full rounded border border-slate-300 px-3 py-2 text-xs dark:border-slate-700 dark:bg-slate-900"
            />
            <input
              type="text"
              required
              placeholder="Evidence Reference"
              value={corrEvidence}
              onChange={(e) => setCorrEvidence(e.target.value)}
              className="w-full rounded border border-slate-300 px-3 py-2 text-xs dark:border-slate-700 dark:bg-slate-900"
            />
            <button type="submit" className="rounded bg-[#0F2942] px-4 py-2 text-xs font-semibold text-white">
              Submit Correction Request
            </button>
          </form>

          <div className="space-y-3 lg:col-span-7">
            {corrections.map((c) => (
              <div key={c.id} className="rounded-xl border border-slate-200 bg-white p-4 text-xs dark:border-slate-800 dark:bg-[#111C2E]">
                <div className="flex items-start justify-between">
                  <div>
                    <div className="font-bold">
                      {c.target_table}.{c.field_name}
                    </div>
                    <div className="text-slate-500">Evidence: {c.evidence_reference}</div>
                    <div className="mt-1">
                      Previous: <code>{JSON.stringify(c.previous_value)}</code> → New:{" "}
                      <code>{JSON.stringify(c.corrected_value)}</code>
                    </div>
                    <p className="mt-1 text-slate-600 dark:text-slate-300">Reason: {c.reason}</p>
                  </div>
                  <StatusBadge status={c.status} lang={lang} />
                </div>
                {c.status === "pending" ? (
                  <div className="mt-3 flex gap-2">
                    <button
                      type="button"
                      onClick={() => handleDecideCorrection(c.id, "approved")}
                      className="rounded bg-emerald-700 px-3 py-1 font-semibold text-white"
                    >
                      Approve (Dual Control)
                    </button>
                    <button
                      type="button"
                      onClick={() => handleDecideCorrection(c.id, "rejected")}
                      className="rounded bg-red-700 px-3 py-1 font-semibold text-white"
                    >
                      Reject
                    </button>
                  </div>
                ) : null}
              </div>
            ))}
          </div>
        </div>
      ) : null}

      {activeTab === "certification" ? (
        <div className="space-y-6">
          <div className="rounded-xl border border-amber-300 bg-amber-50 p-4 text-xs text-amber-950 dark:border-amber-800 dark:bg-amber-950/50 dark:text-amber-100">
            <strong>Fictional Result Workflow Notice:</strong> Tally runs and result certifications here are simulated
            administrative governance demonstrations only.
          </div>

          <div className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-[#111C2E]">
            <h2 className="text-base font-bold">Fictional Simulation Tally Runs ({tallyRuns.length})</h2>
            <div className="mt-3 space-y-2 text-xs">
              {tallyRuns.map((run) => (
                <div key={run.id} className="flex flex-wrap items-center justify-between gap-2 rounded border border-slate-200 p-3 dark:border-slate-700">
                  <div>
                    <div className="font-bold">{run.run_label}</div>
                    <div className="font-mono text-[11px] text-slate-500">Mode: {run.run_mode}</div>
                  </div>
                  <button
                    type="button"
                    onClick={() => handleInitiateDraftResult(run)}
                    className="rounded bg-[#0F2942] px-3 py-1.5 font-semibold text-white"
                  >
                    Initiate Certification Workflow
                  </button>
                </div>
              ))}
            </div>
          </div>

          <div className="space-y-3">
            {certResults.map((res) => (
              <div key={res.id} className="rounded-xl border border-slate-200 bg-white p-4 text-xs dark:border-slate-800 dark:bg-[#111C2E]">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <div className="font-bold">Certified Result Record {res.id.slice(0, 8)}...</div>
                    <div className="text-slate-500">{res.disclaimer_en}</div>
                  </div>
                  <StatusBadge status={res.status} lang={lang} />
                </div>
                <div className="mt-3 flex flex-wrap gap-2">
                  <button
                    type="button"
                    onClick={() => handleResultAction(res.id, "verify")}
                    className="rounded bg-blue-700 px-3 py-1 font-semibold text-white"
                  >
                    1. Verify Reconciliation
                  </button>
                  <button
                    type="button"
                    onClick={() => handleResultAction(res.id, "certify")}
                    className="rounded bg-amber-700 px-3 py-1 font-semibold text-white"
                  >
                    2. Certify (Demo)
                  </button>
                  <button
                    type="button"
                    onClick={() => handleResultAction(res.id, "publish")}
                    className="rounded bg-emerald-700 px-3 py-1 font-semibold text-white"
                  >
                    3. Publish to Public Portal
                  </button>
                </div>
              </div>
            ))}
          </div>
        </div>
      ) : null}

      {activeTab === "simulation" ? (
        <SevenSeatSimulationBoard
          data={simulationData}
          lang={lang}
          interactiveEnabled={true}
          busy={busy}
          onRunCohort={(seatCode, batchCount) =>
            handleSimulationAction({ action: "simulate_cohort", seat_code: seatCode, batch_count: batchCount })
          }
          onResetZero={() => handleSimulationAction({ action: "reset_zero" })}
          onRestoreBaseline={() => handleSimulationAction({ action: "restore_baseline" })}
          onSubmitInteractivePass={(selections) =>
            handleSimulationAction({ action: "my_pass", selections })
          }
        />
      ) : null}

      {activeTab === "audit" ? (
        <div className="space-y-6">
          <div className="flex flex-wrap gap-3">
            <button
              type="button"
              onClick={handleVerifyChain}
              className="rounded-md bg-emerald-700 px-4 py-2 text-xs font-semibold text-white"
            >
              Verify SHA-256 Audit Chain
            </button>
            <button
              type="button"
              onClick={() => handleDownloadAudit("csv")}
              className="rounded-md bg-[#0F2942] px-4 py-2 text-xs font-semibold text-white"
            >
              Export Audit CSV
            </button>
            <button
              type="button"
              onClick={() => handleDownloadAudit("pdf")}
              className="rounded-md border border-[#0F2942] px-4 py-2 text-xs font-semibold text-[#0F2942] dark:border-amber-400 dark:text-amber-300"
            >
              Export Audit PDF
            </button>
          </div>

          <div className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-[#111C2E]">
            <h2 className="text-base font-bold">Immutable Hash-Chained Audit Log ({auditEvents.length})</h2>
            <div className="mt-3 overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-slate-200 text-slate-500 dark:border-slate-700">
                  <tr>
                    <th className="py-2 pr-3">#</th>
                    <th className="py-2 pr-3">Action</th>
                    <th className="py-2 pr-3">Target</th>
                    <th className="py-2 pr-3">Actor Role</th>
                    <th className="py-2">Event SHA-256</th>
                  </tr>
                </thead>
                <tbody>
                  {auditEvents.map((ev) => (
                    <tr key={ev.id} className="border-b border-slate-100 dark:border-slate-800">
                      <td className="py-2 pr-3 font-mono">{ev.sequence_no}</td>
                      <td className="py-2 pr-3 font-semibold">{ev.action}</td>
                      <td className="py-2 pr-3">{ev.target_type}</td>
                      <td className="py-2 pr-3">{ev.actor_role_snapshot}</td>
                      <td className="py-2 font-mono text-[10px]">{ev.event_hash.slice(0, 20)}...</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          <div className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-[#111C2E]">
            <h2 className="text-base font-bold">Security Event Monitoring ({securityEvents.length})</h2>
            <div className="mt-3 space-y-2 text-xs">
              {securityEvents.map((s) => (
                <div key={s.id} className="flex flex-wrap items-center justify-between gap-2 rounded border border-slate-200 p-2.5 dark:border-slate-700">
                  <div>
                    <span className="font-bold uppercase">{s.severity}</span> —{" "}
                    <span className="font-mono">{s.event_type}</span> ({s.ip_address || "local"})
                  </div>
                  <StatusBadge status={s.resolved ? "verified" : "pending"} lang={lang} />
                </div>
              ))}
            </div>
          </div>
        </div>
      ) : null}
    </PortalShell>
  );
}
