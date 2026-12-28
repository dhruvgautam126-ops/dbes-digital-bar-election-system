"use client";

import React, { useCallback, useEffect, useMemo, useState } from "react";
import {
  ApiClientError,
  DbesCrestSvg,
  PortalShell,
  StatCard,
  StatusBadge,
  dbesFetch,
  getApiBaseUrl,
  tCommon,
  type LanguageCode,
} from "@dbes/ui-design-system";

interface AuthUser {
  id: string;
  email: string;
  full_name: string;
  full_name_hi?: string | null;
  roles: Array<{
    role_code: string;
    jurisdiction_id: string | null;
    jurisdiction_code: string | null;
    jurisdiction_name_en: string | null;
  }>;
  permissions: string[];
}

interface AdvocateDoc {
  id: string;
  document_type: string;
  original_filename: string;
  sha256_checksum: string;
  is_fictional_demo: boolean;
  review_status: string;
  reviewer_note: string | null;
}

interface MemberProfileData {
  roll_serial_number: string;
  block_code: string;
  pdf_serial_no: number;
  source_pdf_name: string;
  source_page_no: number;
  source_generated_on: string;
  chamber_no?: string | null;
  relation_type?: string | null;
  guardian_name?: string | null;
  enrollment_number?: string | null;
  ledger_no?: string | null;
  cop_number?: string | null;
  address_full?: string | null;
  mobile_raw?: string | null;
  voter_status_pdf?: string;
  has_photo?: boolean;
  photo_url?: string | null;
}

interface AdvocateRecord {
  id: string;
  full_name: string;
  full_name_hi?: string | null;
  email: string;
  phone_masked?: string | null;
  primary_jurisdiction_id: string;
  jurisdiction_code: string;
  bar_enrollment_number: string;
  cop_number: string | null;
  enrollment_year: number;
  practice_city: string;
  chamber_address_demo: string | null;
  bar_dues_cleared_demo: boolean;
  cop_valid_demo: boolean;
  verification_status: string;
  eligibility_status: string;
  status_note: string | null;
  member_profile?: MemberProfileData | null;
  documents: AdvocateDoc[];
}

interface ElectionItem {
  id: string;
  jurisdiction_id: string;
  jurisdiction_code: string;
  code: string;
  title_en: string;
  title_hi: string;
  status: string;
}

interface EligibilityReviewItem {
  id: string;
  advocate_id: string;
  election_id: string;
  automated_flags: Array<{
    code: string;
    severity: string;
    advisory_only: boolean;
    message_en: string;
    message_hi: string;
  }>;
  checklist_state: Record<string, boolean>;
  final_decision: string | null;
  decision_reason: string | null;
  is_human_verified: boolean;
}

interface NominationItem {
  id: string;
  election_id: string;
  jurisdiction_id: string;
  advocate_name: string;
  bar_enrollment_number: string;
  post_code: string;
  post_title_en: string;
  post_title_hi: string;
  proposer_advocate_ref: string;
  seconder_advocate_ref: string;
  scrutiny_status: string;
  scrutiny_reason: string | null;
}

interface ObjectionItem {
  id: string;
  title: string;
  subject_type: string;
  grounds: string;
  evidence_reference: string | null;
  status: string;
  resolution_reason: string | null;
}

interface AppealItem {
  id: string;
  source_decision_type: string;
  previous_decision_snapshot: Record<string, unknown>;
  grounds: string;
  evidence_reference: string | null;
  status: string;
  decision_reason: string | null;
}

function AuthMemberPhoto({ url, token, alt }: { url: string; token: string; alt: string }) {
  const [src, setSrc] = useState<string | null>(null);
  useEffect(() => {
    let active = true;
    let objUrl: string | null = null;
    fetch(url, { headers: { Authorization: `Bearer ${token}` } })
      .then((r) => (r.ok ? r.blob() : null))
      .then((b) => {
        if (!active || !b) return;
        objUrl = URL.createObjectURL(b);
        setSrc(objUrl);
      })
      .catch(() => {});
    return () => {
      active = false;
      if (objUrl) URL.revokeObjectURL(objUrl);
    };
  }, [url, token]);
  if (!src) {
    return (
      <div className="flex h-20 w-16 shrink-0 items-center justify-center rounded-lg bg-[#0F2942] text-xs font-bold text-white">
        GBA
      </div>
    );
  }
  return (
    <img
      src={src}
      alt={alt}
      className="h-20 w-16 shrink-0 rounded-lg border border-slate-300 object-cover shadow-xs dark:border-slate-600"
    />
  );
}

export default function ScrutinyPortalPage() {
  const [lang, setLang] = useState<LanguageCode>("en");
  const [darkMode, setDarkMode] = useState(false);
  const [activeTab, setActiveTab] = useState("dashboard");

  const [token, setToken] = useState<string | null>(null);
  const [user, setUser] = useState<AuthUser | null>(null);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [totpCode, setTotpCode] = useState("");
  const [challengeToken, setChallengeToken] = useState<string | null>(null);
  const [authError, setAuthError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [bannerMsg, setBannerMsg] = useState<string | null>(null);

  const [selectedJurId, setSelectedJurId] = useState<string>("");
  const [searchTerm, setSearchTerm] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [blockFilter, setBlockFilter] = useState("");
  const [advTotal, setAdvTotal] = useState(0);
  const [lookupRef, setLookupRef] = useState("");
  const [lookupResult, setLookupResult] = useState<string | null>(null);

  const [dashboard, setDashboard] = useState<{
    advocate_status_counts: Record<string, number>;
    open_objections: number;
    pending_appeals: number;
    pending_nominations: number;
  } | null>(null);
  const [elections, setElections] = useState<ElectionItem[]>([]);
  const [advocates, setAdvocates] = useState<AdvocateRecord[]>([]);
  const [reviews, setReviews] = useState<EligibilityReviewItem[]>([]);
  const [nominations, setNominations] = useState<NominationItem[]>([]);
  const [objections, setObjections] = useState<ObjectionItem[]>([]);
  const [appeals, setAppeals] = useState<AppealItem[]>([]);
  const [assignments, setAssignments] = useState<
    Array<{ id: string; target_type: string; target_id: string; outcome: string; due_at: string | null }>
  >([]);

  const [selectedAdv, setSelectedAdv] = useState<AdvocateRecord | null>(null);
  const [selectedElectionId, setSelectedElectionId] = useState<string>("");
  const [decisionStatus, setDecisionStatus] = useState<string>("verified");
  const [decisionReason, setDecisionReason] = useState("");
  const [checkEnroll, setCheckEnroll] = useState(true);
  const [checkCop, setCheckCop] = useState(true);
  const [checkDues, setCheckDues] = useState(true);

  const [nomReasonById, setNomReasonById] = useState<Record<string, string>>({});
  const [objReasonById, setObjReasonById] = useState<Record<string, string>>({});
  const [appReasonById, setAppReasonById] = useState<Record<string, string>>({});
  const [lastSyncedAt, setLastSyncedAt] = useState<string | null>(null);

  const authorizedJurs = useMemo(() => {
    if (!user) return [];
    const seen = new Map<string, { id: string; code: string; name: string }>();
    for (const r of user.roles) {
      if (r.jurisdiction_id && r.jurisdiction_code) {
        seen.set(r.jurisdiction_id, {
          id: r.jurisdiction_id,
          code: r.jurisdiction_code,
          name: r.jurisdiction_name_en || r.jurisdiction_code,
        });
      }
    }
    return Array.from(seen.values());
  }, [user]);

  const loadWorkspaceData = useCallback(
    async (authToken: string, jurId: string) => {
      const jurQuery = jurId ? `?jurisdiction_id=${jurId}` : "";
      const [dash, elecs, advPage, revs, noms, objs, apps, revsAssign] = await Promise.all([
        dbesFetch<{
          advocate_status_counts: Record<string, number>;
          open_objections: number;
          pending_appeals: number;
          pending_nominations: number;
        }>(`/scrutiny/dashboard${jurQuery}`, { token: authToken }),
        dbesFetch<ElectionItem[]>(`/elections/${jurQuery}`, { token: authToken }),
        dbesFetch<{ items: AdvocateRecord[]; total: number }>(
          `/advocates/${jurQuery}${jurQuery ? "&" : "?"}page_size=50${
            searchTerm ? `&search=${encodeURIComponent(searchTerm)}` : ""
          }${statusFilter ? `&verification_status=${encodeURIComponent(statusFilter)}` : ""}${
            blockFilter ? `&block_code=${encodeURIComponent(blockFilter)}` : ""
          }`,
          { token: authToken }
        ),
        dbesFetch<EligibilityReviewItem[]>(`/eligibility/reviews${jurQuery}`, { token: authToken }),
        dbesFetch<NominationItem[]>(`/nominations/${jurQuery}`, { token: authToken }),
        dbesFetch<ObjectionItem[]>(`/scrutiny/objections${jurQuery}`, { token: authToken }),
        dbesFetch<AppealItem[]>(`/appeals/${jurQuery}`, { token: authToken }),
        dbesFetch<Array<{ id: string; target_type: string; target_id: string; outcome: string; due_at: string | null }>>(
          `/scrutiny/reviews${jurQuery}`,
          { token: authToken }
        ),
      ]);
      setDashboard(dash);
      setElections(elecs);
      setAdvocates(advPage.items);
      setAdvTotal(advPage.total ?? advPage.items.length);
      setReviews(revs);
      setNominations(noms);
      setObjections(objs);
      setAppeals(apps);
      setAssignments(revsAssign);
      setSelectedAdv((prev) => {
        if (!prev) return advPage.items[0] || null;
        return advPage.items.find((a) => a.id === prev.id) || advPage.items[0] || null;
      });
      setSelectedElectionId((prev) => prev || elecs[0]?.id || "");
      setLastSyncedAt(new Date().toLocaleTimeString("en-IN", { hour12: false }));
    },
    [searchTerm, statusFilter, blockFilter]
  );

  useEffect(() => {
    if (token) {
      loadWorkspaceData(token, selectedJurId).catch((err) => {
        setBannerMsg(err instanceof Error ? err.message : "Failed to load scrutiny data.");
      });
      const timer = setInterval(() => {
        loadWorkspaceData(token, selectedJurId).catch(() => {});
      }, 12000);
      return () => clearInterval(timer);
    }
  }, [token, selectedJurId, loadWorkspaceData]);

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
        body: JSON.stringify({
          email,
          password,
          totp_code: totpCode.trim() || null,
        }),
      });
      if (resp.mfa_required && resp.challenge_token) {
        setChallengeToken(resp.challenge_token);
        return;
      }
      if (!resp.access_token || !resp.user) throw new Error("Missing token");
      if (!resp.user.permissions.includes("scrutiny:review")) {
        throw new Error("Access denied: this portal is restricted to authorized Scrutiny Officers.");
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
      if (!resp.user.permissions.includes("scrutiny:review")) {
        throw new Error("Access denied: account lacks scrutiny officer permissions.");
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
    if (token) {
      await dbesFetch("/auth/logout", { method: "POST", token }).catch(() => {});
    }
    setToken(null);
    setUser(null);
    setSelectedAdv(null);
    setChallengeToken(null);
    setTotpCode("");
  }

  async function handleLookupEnrollment() {
    if (!token || !lookupRef.trim()) return;
    const targetJur = selectedJurId || authorizedJurs[0]?.id;
    if (!targetJur) return;
    try {
      const res = await dbesFetch<{ matched: boolean; enrollment_number: string; advocate: AdvocateRecord | null }>(
        `/advocates/lookup-enrollment?enrollment_number=${encodeURIComponent(lookupRef)}&jurisdiction_id=${targetJur}`,
        { token }
      );
      setLookupResult(
        res.matched && res.advocate
          ? `Matched: ${res.advocate.full_name} (${res.advocate.verification_status})`
          : `No advocate matching "${res.enrollment_number}" in active jurisdiction.`
      );
    } catch (err) {
      setLookupResult((err as Error).message);
    }
  }

  async function handleRunAdvisoryCheck() {
    if (!token || !selectedAdv) return;
    const elec = elections.find((el) => el.jurisdiction_id === selectedAdv.primary_jurisdiction_id);
    if (!elec) {
      setBannerMsg("No election configured for this advocate's jurisdiction.");
      return;
    }
    setBusy(true);
    try {
      await dbesFetch(`/eligibility/reviews/${selectedAdv.id}/run-advisory-check?election_id=${elec.id}`, {
        method: "POST",
        token,
      });
      setBannerMsg("Advisory discrepancy check completed (human review still mandatory).");
      await loadWorkspaceData(token, selectedJurId);
    } catch (err) {
      setBannerMsg((err as Error).message);
    } finally {
      setBusy(false);
    }
  }

  async function handleHumanDecision(e: React.FormEvent) {
    e.preventDefault();
    if (!token || !selectedAdv) return;
    const elec = elections.find((el) => el.jurisdiction_id === selectedAdv.primary_jurisdiction_id);
    if (!elec) return;
    setBusy(true);
    try {
      await dbesFetch(`/eligibility/reviews/${selectedAdv.id}/decide`, {
        method: "POST",
        token,
        body: JSON.stringify({
          election_id: elec.id,
          verification_status: decisionStatus,
          eligibility_status: decisionStatus,
          checklist_state: {
            enrollment_checked: checkEnroll,
            cop_checked: checkCop,
            dues_checked: checkDues,
          },
          decision_reason: decisionReason,
        }),
      });
      setDecisionReason("");
      setBannerMsg("Human scrutiny decision saved and hash-chained in audit log.");
      await loadWorkspaceData(token, selectedJurId);
    } catch (err) {
      setBannerMsg((err as Error).message);
    } finally {
      setBusy(false);
    }
  }

  async function handleDocReview(docId: string, reviewStatus: "accepted" | "flagged" | "rejected") {
    if (!token) return;
    setBusy(true);
    try {
      await dbesFetch(`/advocates/documents/${docId}/review`, {
        method: "POST",
        token,
        body: JSON.stringify({
          review_status: reviewStatus,
          reviewer_note: `Officer marked demo document ${reviewStatus} during checklist scrutiny.`,
        }),
      });
      await loadWorkspaceData(token, selectedJurId);
    } catch (err) {
      setBannerMsg((err as Error).message);
    } finally {
      setBusy(false);
    }
  }

  async function handleNominationDecision(nomId: string, newStatus: "accepted" | "rejected") {
    if (!token) return;
    const reason = nomReasonById[nomId] || `Officer marked nomination ${newStatus} after proposer/seconder check.`;
    await dbesFetch(`/nominations/${nomId}/scrutiny`, {
      method: "POST",
      token,
      body: JSON.stringify({ scrutiny_status: newStatus, scrutiny_reason: reason }),
    });
    await loadWorkspaceData(token, selectedJurId);
  }

  async function handleObjectionResolve(objId: string, newStatus: "upheld" | "dismissed") {
    if (!token) return;
    const reason = objReasonById[objId] || `Scrutiny officer resolved objection as ${newStatus}.`;
    await dbesFetch(`/scrutiny/objections/${objId}/resolve`, {
      method: "POST",
      token,
      body: JSON.stringify({ status: newStatus, resolution_reason: reason }),
    });
    await loadWorkspaceData(token, selectedJurId);
  }

  async function handleAppealDecision(appId: string, newStatus: "allowed" | "dismissed") {
    if (!token) return;
    const reason = appReasonById[appId] || `Appellate officer decided appeal (${newStatus}) preserving prior record.`;
    await dbesFetch(`/appeals/${appId}/decide`, {
      method: "POST",
      token,
      body: JSON.stringify({ status: newStatus, decision_reason: reason }),
    });
    await loadWorkspaceData(token, selectedJurId);
  }

  async function downloadReport(kind: "csv" | "pdf") {
    if (!token) return;
    const jurParam = selectedJurId ? `?jurisdiction_id=${selectedJurId}` : "";
    const resp = await fetch(`${getApiBaseUrl()}/reporting/scrutiny.${kind}${jurParam}`, {
      headers: { Authorization: `Bearer ${token}` },
    });
    const blob = await resp.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `dbes_scrutiny_report.${kind}`;
    a.click();
    URL.revokeObjectURL(url);
  }

  const navItems = [
    { id: "dashboard", labelEn: "Officer Dashboard", labelHi: "अधिकारी डैशबोर्ड" },
    { id: "advocates", labelEn: "Advocate Scrutiny", labelHi: "अधिवक्ता संवीक्षा" },
    { id: "nominations", labelEn: "Nominations", labelHi: "नामांकन" },
    { id: "objections", labelEn: "Objections", labelHi: "आपत्तियाँ" },
    { id: "appeals", labelEn: "Appeals", labelHi: "अपील" },
    { id: "reports", labelEn: "Reports & History", labelHi: "रिपोर्ट और इतिहास" },
  ];

  const activeAdvReview = selectedAdv ? reviews.find((r) => r.advocate_id === selectedAdv.id) : null;

  if (!token || !user) {
    return (
      <PortalShell
        portal="scrutiny"
        portalBadge={lang === "hi" ? "प्रतिबंधित संवीक्षा पोर्टल" : "Restricted Scrutiny Portal"}
        lang={lang}
        onToggleLang={() => setLang((l) => (l === "en" ? "hi" : "en"))}
        darkMode={darkMode}
        onToggleTheme={() => setDarkMode((d) => !d)}
        navItems={[{ id: "login", labelEn: "Officer Authentication", labelHi: "अधिकारी प्रमाणीकरण" }]}
        activeTab="login"
        onSelectTab={() => {}}
      >
        <div className="mx-auto max-w-md rounded-xl border border-slate-200 bg-white p-6 shadow-sm dark:border-slate-800 dark:bg-[#111C2E]">
          <div className="flex items-center gap-3">
            <DbesCrestSvg />
            <div>
              <h1 className="text-lg font-bold text-[#0F2942] dark:text-white">
                {lang === "hi" ? "अधिकृत संवीक्षा अधिकारी लॉगिन" : "Authorized Scrutiny Officer Sign In"}
              </h1>
              <p className="text-xs text-slate-600 dark:text-slate-400">
                {lang === "hi"
                  ? "केवल क्षेत्राधिकार-सीमित संवीक्षा अधिकारियों हेतु (MFA आवश्यक)"
                  : "Jurisdiction-isolated access with Multi-Factor Authentication"}
              </p>
            </div>
          </div>

          <div className="mt-4 rounded-md border border-blue-200 bg-blue-50 p-3 text-xs text-blue-900 dark:border-blue-800 dark:bg-blue-950/40 dark:text-blue-200">
            {tCommon(lang, "humanControlNotice")}
          </div>

          {authError ? (
            <div role="alert" className="mt-3 rounded-md border border-red-300 bg-red-50 p-3 text-xs font-medium text-red-900 dark:border-red-800 dark:bg-red-950/60 dark:text-red-200">
              {authError}
            </div>
          ) : null}

          {!challengeToken ? (
            <form onSubmit={handleLogin} className="mt-4 space-y-3">
              <div>
                <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300">
                  {lang === "hi" ? "अधिकारी ईमेल" : "Officer Email"}
                </label>
                <input
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="scrutiny.gba@dbes.demo"
                  className="mt-1 w-full rounded-md border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-[#0F2942] focus:outline-none dark:border-slate-700 dark:bg-slate-900 dark:text-slate-100"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300">
                  {lang === "hi" ? "पासवर्ड" : "Password"}
                </label>
                <input
                  type="password"
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  className="mt-1 w-full rounded-md border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-[#0F2942] focus:outline-none dark:border-slate-700 dark:bg-slate-900 dark:text-slate-100"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300">
                  {lang === "hi" ? "TOTP MFA कोड (वैकल्पिक यदि अगले चरण में दें)" : "TOTP MFA Code (optional before challenge)"}
                </label>
                <input
                  type="text"
                  inputMode="numeric"
                  maxLength={6}
                  value={totpCode}
                  onChange={(e) => setTotpCode(e.target.value)}
                  placeholder="6-digit code"
                  className="mt-1 w-full rounded-md border border-slate-300 bg-white px-3 py-2 text-sm font-mono text-slate-900 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-100"
                />
              </div>
              <button
                type="submit"
                disabled={busy}
                className="w-full rounded-md bg-[#0F2942] px-4 py-2 text-sm font-semibold text-white transition hover:bg-[#1E3A5F] disabled:opacity-60"
              >
                {busy ? "Verifying..." : tCommon(lang, "signIn")}
              </button>
              <p className="text-[11px] text-slate-500 dark:text-slate-400">
                Local demo credentials and TOTP secrets are generated locally in{" "}
                <code>D:\DBES\.runtime\LOCAL_DEMO_CREDENTIALS.txt</code>.
              </p>
            </form>
          ) : (
            <form onSubmit={handleMfaVerify} className="mt-4 space-y-3">
              <p className="text-xs font-medium text-slate-700 dark:text-slate-300">
                Enter your 6-digit TOTP authenticator code to complete restricted Scrutiny Officer verification.
              </p>
              <input
                type="text"
                required
                inputMode="numeric"
                maxLength={6}
                value={totpCode}
                onChange={(e) => setTotpCode(e.target.value)}
                placeholder="123456"
                className="w-full rounded-md border border-slate-300 bg-white px-3 py-2 text-center font-mono text-lg tracking-widest dark:border-slate-700 dark:bg-slate-900"
              />
              <button
                type="submit"
                disabled={busy}
                className="w-full rounded-md bg-[#0F2942] px-4 py-2 text-sm font-semibold text-white hover:bg-[#1E3A5F]"
              >
                Complete MFA Verification
              </button>
            </form>
          )}
        </div>
      </PortalShell>
    );
  }

  return (
    <PortalShell
      portal="scrutiny"
      portalBadge={lang === "hi" ? "संवीक्षा पोर्टल" : "Scrutiny Workbench"}
      lang={lang}
      onToggleLang={() => setLang((l) => (l === "en" ? "hi" : "en"))}
      darkMode={darkMode}
      onToggleTheme={() => setDarkMode((d) => !d)}
      navItems={navItems}
      activeTab={activeTab}
      onSelectTab={setActiveTab}
      userEmail={user.email}
      onSignOut={handleSignOut}
      onRefresh={() => loadWorkspaceData(token, selectedJurId).catch(() => {})}
      lastSyncedAt={lastSyncedAt}
      headerRight={
        <select
          aria-label="Select jurisdiction"
          value={selectedJurId}
          onChange={(e) => setSelectedJurId(e.target.value)}
          className="rounded-md border border-slate-500 bg-slate-800 px-2.5 py-1.5 text-xs font-semibold text-white"
        >
          {authorizedJurs.map((j) => (
            <option key={j.id} value={j.id}>
              {j.code} — {j.name}
            </option>
          ))}
        </select>
      }
    >
      {bannerMsg ? (
        <div className="mb-4 flex items-center justify-between rounded-md border border-sky-300 bg-sky-50 px-4 py-2.5 text-xs font-medium text-sky-950 dark:border-sky-800 dark:bg-sky-950/60 dark:text-sky-100">
          <span>{bannerMsg}</span>
          <button type="button" onClick={() => setBannerMsg(null)} className="ml-3 font-bold">
            ✕
          </button>
        </div>
      ) : null}

      <div className="mb-5 rounded-lg border border-slate-200 bg-white p-3.5 text-xs text-slate-700 dark:border-slate-800 dark:bg-[#111C2E] dark:text-slate-300">
        <strong className="text-[#0F2942] dark:text-amber-400">Human-Only Scrutiny Rule:</strong>{" "}
        {tCommon(lang, "humanControlNotice")}
      </div>

      {activeTab === "dashboard" ? (
        <div className="space-y-6">
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <StatCard
              label={lang === "hi" ? "सत्यापित अधिवक्ता" : "Verified Advocates"}
              value={dashboard?.advocate_status_counts?.verified ?? 0}
              tone="emerald"
            />
            <StatCard
              label={lang === "hi" ? "समीक्षाधीन / प्रस्तुत" : "Pending / Under Review"}
              value={
                (dashboard?.advocate_status_counts?.submitted ?? 0) +
                (dashboard?.advocate_status_counts?.under_review ?? 0) +
                (dashboard?.advocate_status_counts?.additional_info_required ?? 0)
              }
              tone="amber"
            />
            <StatCard
              label={lang === "hi" ? "खुली आपत्तियाँ" : "Open Objections"}
              value={dashboard?.open_objections ?? 0}
              tone="crimson"
            />
            <StatCard
              label={lang === "hi" ? "लंबित अपील व नामांकन" : "Pending Appeals & Noms"}
              value={(dashboard?.pending_appeals ?? 0) + (dashboard?.pending_nominations ?? 0)}
            />
          </div>

          <div className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-[#111C2E]">
            <h2 className="text-base font-bold text-[#0F2942] dark:text-white">
              {lang === "hi" ? "नामांकन संदर्भ त्वरित मिलान" : "Enrollment Reference Quick Match"}
            </h2>
            <div className="mt-3 flex flex-wrap gap-2">
              <input
                type="text"
                value={lookupRef}
                onChange={(e) => setLookupRef(e.target.value)}
                placeholder="UP/DEMO/GBA/1001"
                className="min-w-[240px] flex-1 rounded-md border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-900"
              />
              <button
                type="button"
                onClick={handleLookupEnrollment}
                className="rounded-md bg-[#0F2942] px-4 py-2 text-sm font-semibold text-white hover:bg-[#1E3A5F]"
              >
                Verify Reference
              </button>
            </div>
            {lookupResult ? (
              <p className="mt-2 text-xs font-medium text-slate-700 dark:text-slate-300">{lookupResult}</p>
            ) : null}
          </div>
        </div>
      ) : null}

      {activeTab === "advocates" ? (
        <div className="grid gap-6 lg:grid-cols-12">
          <div className="space-y-4 lg:col-span-5">
            <div className="flex flex-wrap gap-2">
              <input
                type="search"
                value={searchTerm}
                onChange={(e) => setSearchTerm(e.target.value)}
                placeholder={lang === "hi" ? "नाम या नामांकन खोजें..." : "Search name or enrollment..."}
                className="flex-1 rounded-md border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-900"
              />
              <select
                value={statusFilter}
                onChange={(e) => setStatusFilter(e.target.value)}
                className="rounded-md border border-slate-300 bg-white px-2.5 py-2 text-xs dark:border-slate-700 dark:bg-slate-900"
              >
                <option value="">All Statuses</option>
                <option value="submitted">Submitted</option>
                <option value="under_review">Under Review</option>
                <option value="additional_info_required">Additional Info Required</option>
                <option value="verified">Verified</option>
                <option value="appeal_pending">Appeal Pending</option>
                <option value="rejected">Rejected</option>
              </select>
              <select
                aria-label="Filter by block"
                value={blockFilter}
                onChange={(e) => setBlockFilter(e.target.value)}
                className="rounded-md border border-slate-300 bg-white px-2.5 py-2 text-xs dark:border-slate-700 dark:bg-slate-900"
              >
                <option value="">All Blocks</option>
                <option value="M">Chamber 1–1130 (M)</option>
                <option value="C">C Block</option>
                <option value="D">D Block</option>
                <option value="E">E Block</option>
                <option value="CBI">CBI Block</option>
                <option value="NB">NB Block</option>
              </select>
            </div>
            <div className="text-[11px] font-mono text-slate-500">
              Showing {advocates.length} of {advTotal.toLocaleString()} matching advocate profiles
            </div>

            <div className="space-y-2">
              {advocates.map((adv) => (
                <button
                  key={adv.id}
                  type="button"
                  onClick={() => setSelectedAdv(adv)}
                  className={`w-full rounded-lg border p-3.5 text-left transition ${
                    selectedAdv?.id === adv.id
                      ? "border-[#0F2942] bg-blue-50/60 dark:border-amber-500 dark:bg-slate-800/80"
                      : "border-slate-200 bg-white hover:border-slate-300 dark:border-slate-800 dark:bg-[#111C2E]"
                  }`}
                >
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <div className="text-sm font-bold">{adv.full_name}</div>
                      <div className="font-mono text-xs text-slate-600 dark:text-slate-400">
                        {adv.bar_enrollment_number} • {adv.jurisdiction_code}
                      </div>
                    </div>
                    <StatusBadge status={adv.eligibility_status} lang={lang} />
                  </div>
                </button>
              ))}
            </div>
          </div>

          <div className="lg:col-span-7">
            {selectedAdv ? (
              <div className="space-y-5 rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-[#111C2E]">
                <div className="flex flex-wrap items-start justify-between gap-3 border-b border-slate-200 pb-4 dark:border-slate-800">
                  <div className="flex items-start gap-3">
                    {selectedAdv.member_profile?.has_photo && selectedAdv.member_profile.photo_url ? (
                      <AuthMemberPhoto
                        url={`${new URL(getApiBaseUrl()).origin}${selectedAdv.member_profile.photo_url}`}
                        token={token}
                        alt={selectedAdv.full_name}
                      />
                    ) : null}
                    <div>
                      <h2 className="text-lg font-bold text-[#0F2942] dark:text-white">
                        {selectedAdv.full_name}
                      </h2>
                      {selectedAdv.member_profile?.guardian_name ? (
                        <p className="text-xs font-medium text-slate-600 dark:text-slate-300">
                          {selectedAdv.member_profile.relation_type || "S/O"}:{" "}
                          {selectedAdv.member_profile.guardian_name}
                        </p>
                      ) : null}
                      <p className="font-mono text-xs text-slate-600 dark:text-slate-400">
                        {selectedAdv.bar_enrollment_number} | CoP: {selectedAdv.cop_number || "Not Provided"} | Year:{" "}
                        {selectedAdv.enrollment_year}
                      </p>
                      <p className="mt-1 text-xs text-slate-500">
                        City: {selectedAdv.practice_city} | Bar Dues Cleared:{" "}
                        {selectedAdv.bar_dues_cleared_demo ? "Yes (Demo)" : "Pending"}
                      </p>
                      <p className="mt-0.5 font-mono text-[11px] text-slate-500">
                        Email: {selectedAdv.email} | Mobile:{" "}
                        {selectedAdv.member_profile?.mobile_raw || selectedAdv.phone_masked || "Not linked"}
                      </p>
                    </div>
                  </div>
                  <div className="flex flex-col items-end gap-1">
                    <StatusBadge status={selectedAdv.eligibility_status} lang={lang} />
                    <button
                      type="button"
                      onClick={handleRunAdvisoryCheck}
                      disabled={busy}
                      className="mt-1 rounded border border-[#0F2942] px-2.5 py-1 text-xs font-semibold text-[#0F2942] hover:bg-slate-100 dark:border-amber-400 dark:text-amber-300 dark:hover:bg-slate-800"
                    >
                      Run Advisory Discrepancy Check
                    </button>
                  </div>
                </div>

                {selectedAdv.member_profile ? (
                  <div className="rounded-lg border border-slate-200 bg-slate-50 p-3.5 text-xs dark:border-slate-700 dark:bg-slate-900">
                    <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
                      <span className="font-bold uppercase tracking-wider text-[#0F2942] dark:text-amber-400">
                        Official PDF Member Profile (Restricted Officer View)
                      </span>
                      <span className="font-mono text-[10px] text-slate-500">
                        {selectedAdv.member_profile.roll_serial_number} • Block {selectedAdv.member_profile.block_code}
                      </span>
                    </div>
                    <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
                      <div>
                        <div className="text-[10px] text-slate-500">Chamber No.</div>
                        <div className="font-mono font-semibold">{selectedAdv.member_profile.chamber_no || "—"}</div>
                      </div>
                      <div>
                        <div className="text-[10px] text-slate-500">Ledger No.</div>
                        <div className="font-mono font-semibold">{selectedAdv.member_profile.ledger_no || "—"}</div>
                      </div>
                      <div>
                        <div className="text-[10px] text-slate-500">PDF Status</div>
                        <div className="font-semibold text-emerald-700 dark:text-emerald-400">
                          {selectedAdv.member_profile.voter_status_pdf || "Active"}
                        </div>
                      </div>
                      <div className="sm:col-span-2 lg:col-span-3">
                        <div className="text-[10px] text-slate-500">Full PDF Address</div>
                        <div className="font-medium text-slate-800 dark:text-slate-200">
                          {selectedAdv.member_profile.address_full || "Not provided in PDF"}
                        </div>
                      </div>
                      <div className="sm:col-span-2 lg:col-span-3 text-[10px] text-slate-500">
                        Source: <span className="font-mono">{selectedAdv.member_profile.source_pdf_name}</span> • Page{" "}
                        {selectedAdv.member_profile.source_page_no} • Generated{" "}
                        {selectedAdv.member_profile.source_generated_on}
                      </div>
                    </div>
                  </div>
                ) : null}

                <div>
                  <h3 className="text-xs font-bold uppercase tracking-wider text-slate-500">
                    Advisory Discrepancy & Duplicate Alerts (Non-Binding)
                  </h3>
                  {activeAdvReview && activeAdvReview.automated_flags.length > 0 ? (
                    <ul className="mt-2 space-y-1.5">
                      {activeAdvReview.automated_flags.map((flag, i) => (
                        <li
                          key={i}
                          className="rounded border border-amber-300 bg-amber-50 px-3 py-2 text-xs text-amber-950 dark:border-amber-800 dark:bg-amber-950/40 dark:text-amber-200"
                        >
                          <strong>[{flag.code}]</strong> {lang === "hi" ? flag.message_hi : flag.message_en}
                        </li>
                      ))}
                    </ul>
                  ) : (
                    <p className="mt-1.5 text-xs text-emerald-700 dark:text-emerald-300">
                      No discrepancy flags raised in latest advisory check.
                    </p>
                  )}
                </div>

                <div>
                  <h3 className="text-xs font-bold uppercase tracking-wider text-slate-500">
                    Fictional Demo Documents ({selectedAdv.documents.length})
                  </h3>
                  <div className="mt-2 space-y-2">
                    {selectedAdv.documents.map((doc) => (
                      <div
                        key={doc.id}
                        className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-slate-200 px-3 py-2 text-xs dark:border-slate-700"
                      >
                        <div>
                          <span className="font-semibold">{doc.document_type}</span> — {doc.original_filename}
                          <div className="font-mono text-[10px] text-slate-500">
                            SHA-256: {doc.sha256_checksum.slice(0, 20)}...
                          </div>
                        </div>
                        <div className="flex items-center gap-1.5">
                          <StatusBadge status={doc.review_status} lang={lang} />
                          <button
                            type="button"
                            onClick={() => handleDocReview(doc.id, "accepted")}
                            className="rounded bg-emerald-700 px-2 py-0.5 text-[11px] font-semibold text-white"
                          >
                            Accept
                          </button>
                          <button
                            type="button"
                            onClick={() => handleDocReview(doc.id, "flagged")}
                            className="rounded bg-amber-600 px-2 py-0.5 text-[11px] font-semibold text-white"
                          >
                            Flag
                          </button>
                        </div>
                      </div>
                    ))}
                  </div>
                </div>

                <form onSubmit={handleHumanDecision} className="space-y-3 border-t border-slate-200 pt-4 dark:border-slate-800">
                  <h3 className="text-sm font-bold text-[#0F2942] dark:text-white">
                    Authorized Human Eligibility Decision
                  </h3>
                  <div className="flex flex-wrap gap-4 text-xs">
                    <label className="flex items-center gap-1.5">
                      <input type="checkbox" checked={checkEnroll} onChange={(e) => setCheckEnroll(e.target.checked)} />
                      Enrollment Ref Matched
                    </label>
                    <label className="flex items-center gap-1.5">
                      <input type="checkbox" checked={checkCop} onChange={(e) => setCheckCop(e.target.checked)} />
                      CoP Verified
                    </label>
                    <label className="flex items-center gap-1.5">
                      <input type="checkbox" checked={checkDues} onChange={(e) => setCheckDues(e.target.checked)} />
                      Bar Dues / Chamber Checked
                    </label>
                  </div>
                  <div className="grid gap-3 sm:grid-cols-2">
                    <div>
                      <label className="block text-xs font-semibold">Final Human Determination</label>
                      <select
                        value={decisionStatus}
                        onChange={(e) => setDecisionStatus(e.target.value)}
                        className="mt-1 w-full rounded-md border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-900"
                      >
                        <option value="verified">Verified (Eligible)</option>
                        <option value="additional_info_required">Additional Information Required</option>
                        <option value="under_review">Keep Under Review</option>
                        <option value="rejected">Rejected (With Recorded Reason)</option>
                      </select>
                    </div>
                    <div>
                      <label className="block text-xs font-semibold">Written Scrutiny Reason (Min 8 chars)</label>
                      <input
                        type="text"
                        required
                        minLength={8}
                        value={decisionReason}
                        onChange={(e) => setDecisionReason(e.target.value)}
                        placeholder="Verified demo documents and CoP validity..."
                        className="mt-1 w-full rounded-md border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-900"
                      />
                    </div>
                  </div>
                  <button
                    type="submit"
                    disabled={busy}
                    className="rounded-md bg-[#0F2942] px-4 py-2 text-sm font-semibold text-white hover:bg-[#1E3A5F]"
                  >
                    Record Human Decision & Update Roll
                  </button>
                </form>
              </div>
            ) : (
              <p className="text-sm text-slate-500">{tCommon(lang, "noRecords")}</p>
            )}
          </div>
        </div>
      ) : null}

      {activeTab === "nominations" ? (
        <div className="space-y-4">
          {nominations.map((nom) => (
            <div
              key={nom.id}
              className="rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-[#111C2E]"
            >
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <div className="text-sm font-bold">
                    {nom.advocate_name} — {lang === "hi" ? nom.post_title_hi : nom.post_title_en}
                  </div>
                  <div className="font-mono text-xs text-slate-500">
                    Enrollment: {nom.bar_enrollment_number} | Proposer: {nom.proposer_advocate_ref} | Seconder:{" "}
                    {nom.seconder_advocate_ref}
                  </div>
                  {nom.scrutiny_reason ? (
                    <p className="mt-1 text-xs text-slate-600 dark:text-slate-300">Note: {nom.scrutiny_reason}</p>
                  ) : null}
                </div>
                <StatusBadge status={nom.scrutiny_status} lang={lang} />
              </div>
              <div className="mt-3 flex flex-wrap gap-2">
                <input
                  type="text"
                  placeholder="Scrutiny rationale..."
                  value={nomReasonById[nom.id] || ""}
                  onChange={(e) => setNomReasonById((m) => ({ ...m, [nom.id]: e.target.value }))}
                  className="min-w-[240px] flex-1 rounded border border-slate-300 px-3 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-900"
                />
                <button
                  type="button"
                  onClick={() => handleNominationDecision(nom.id, "accepted")}
                  className="rounded bg-emerald-700 px-3 py-1.5 text-xs font-semibold text-white"
                >
                  Accept Nomination
                </button>
                <button
                  type="button"
                  onClick={() => handleNominationDecision(nom.id, "rejected")}
                  className="rounded bg-red-700 px-3 py-1.5 text-xs font-semibold text-white"
                >
                  Reject Nomination
                </button>
              </div>
            </div>
          ))}
        </div>
      ) : null}

      {activeTab === "objections" ? (
        <div className="space-y-4">
          {objections.map((obj) => (
            <div
              key={obj.id}
              className="rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-[#111C2E]"
            >
              <div className="flex items-start justify-between gap-2">
                <div>
                  <div className="text-sm font-bold">{obj.title}</div>
                  <div className="text-xs text-slate-500">
                    Subject: {obj.subject_type} | Evidence: {obj.evidence_reference || "None"}
                  </div>
                  <p className="mt-1 text-xs text-slate-700 dark:text-slate-300">{obj.grounds}</p>
                </div>
                <StatusBadge status={obj.status} lang={lang} />
              </div>
              <div className="mt-3 flex flex-wrap gap-2">
                <input
                  type="text"
                  placeholder="Resolution reason..."
                  value={objReasonById[obj.id] || ""}
                  onChange={(e) => setObjReasonById((m) => ({ ...m, [obj.id]: e.target.value }))}
                  className="flex-1 rounded border border-slate-300 px-3 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-900"
                />
                <button
                  type="button"
                  onClick={() => handleObjectionResolve(obj.id, "upheld")}
                  className="rounded bg-emerald-700 px-3 py-1.5 text-xs font-semibold text-white"
                >
                  Uphold
                </button>
                <button
                  type="button"
                  onClick={() => handleObjectionResolve(obj.id, "dismissed")}
                  className="rounded bg-slate-700 px-3 py-1.5 text-xs font-semibold text-white"
                >
                  Dismiss
                </button>
              </div>
            </div>
          ))}
        </div>
      ) : null}

      {activeTab === "appeals" ? (
        <div className="space-y-4">
          {appeals.map((app) => (
            <div
              key={app.id}
              className="rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-[#111C2E]"
            >
              <div className="flex items-start justify-between gap-2">
                <div>
                  <div className="text-sm font-bold">
                    Appeal ({app.source_decision_type}) — Evidence: {app.evidence_reference || "N/A"}
                  </div>
                  <p className="mt-1 text-xs text-slate-700 dark:text-slate-300">{app.grounds}</p>
                </div>
                <StatusBadge status={app.status} lang={lang} />
              </div>
              <div className="mt-2 rounded bg-slate-100 p-2.5 font-mono text-[11px] dark:bg-slate-900">
                <strong>Preserved Prior Decision Snapshot:</strong>{" "}
                {JSON.stringify(app.previous_decision_snapshot)}
              </div>
              <div className="mt-3 flex flex-wrap gap-2">
                <input
                  type="text"
                  placeholder="Appellate decision reason..."
                  value={appReasonById[app.id] || ""}
                  onChange={(e) => setAppReasonById((m) => ({ ...m, [app.id]: e.target.value }))}
                  className="flex-1 rounded border border-slate-300 px-3 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-900"
                />
                <button
                  type="button"
                  onClick={() => handleAppealDecision(app.id, "allowed")}
                  className="rounded bg-emerald-700 px-3 py-1.5 text-xs font-semibold text-white"
                >
                  Allow Appeal
                </button>
                <button
                  type="button"
                  onClick={() => handleAppealDecision(app.id, "dismissed")}
                  className="rounded bg-red-700 px-3 py-1.5 text-xs font-semibold text-white"
                >
                  Dismiss Appeal
                </button>
              </div>
            </div>
          ))}
        </div>
      ) : null}

      {activeTab === "reports" ? (
        <div className="space-y-5">
          <div className="flex flex-wrap gap-3 rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-[#111C2E]">
            <button
              type="button"
              onClick={() => downloadReport("csv")}
              className="rounded-md bg-[#0F2942] px-4 py-2 text-sm font-semibold text-white hover:bg-[#1E3A5F]"
            >
              Export Scrutiny Report (CSV)
            </button>
            <button
              type="button"
              onClick={() => downloadReport("pdf")}
              className="rounded-md border border-[#0F2942] px-4 py-2 text-sm font-semibold text-[#0F2942] hover:bg-slate-100 dark:border-amber-400 dark:text-amber-300"
            >
              Export Scrutiny Report (PDF)
            </button>
          </div>
          <div className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-[#111C2E]">
            <h2 className="text-base font-bold">Review Assignments & Deadlines ({assignments.length})</h2>
            <div className="mt-3 overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-slate-200 text-slate-500 dark:border-slate-700">
                  <tr>
                    <th className="py-2 pr-4">Target Type</th>
                    <th className="py-2 pr-4">Target ID</th>
                    <th className="py-2 pr-4">Outcome</th>
                    <th className="py-2">Deadline</th>
                  </tr>
                </thead>
                <tbody>
                  {assignments.map((a) => (
                    <tr key={a.id} className="border-b border-slate-100 dark:border-slate-800">
                      <td className="py-2 pr-4 font-semibold">{a.target_type}</td>
                      <td className="py-2 pr-4 font-mono">{a.target_id.slice(0, 12)}...</td>
                      <td className="py-2 pr-4">
                        <StatusBadge status={a.outcome} lang={lang} />
                      </td>
                      <td className="py-2">{a.due_at || "N/A"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      ) : null}
    </PortalShell>
  );
}
