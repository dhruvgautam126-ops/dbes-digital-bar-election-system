"use client";

import React from "react";
import { COMMON_STRINGS, tCommon } from "./i18n";
import { STATUS_REGISTRY, type LanguageCode, type PortalKind } from "./tokens";

export function DbesCrestSvg({ className = "h-10 w-10 shrink-0" }: { className?: string }) {
  return (
    <svg
      width={40}
      height={40}
      viewBox="0 0 48 48"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      className={className}
      aria-hidden="true"
    >
      <rect width="48" height="48" rx="10" fill="#0F2942" />
      <rect x="2.5" y="2.5" width="43" height="43" rx="8" stroke="#D97706" strokeWidth="1.5" />
      <path d="M24 10V36M16 36H32M13 17H35" stroke="#F8FAFC" strokeWidth="2.2" strokeLinecap="round" />
      <path d="M13 17L9.5 25.5H16.5L13 17Z" stroke="#FBBF24" strokeWidth="1.6" strokeLinejoin="round" />
      <path d="M35 17L31.5 25.5H38.5L35 17Z" stroke="#FBBF24" strokeWidth="1.6" strokeLinejoin="round" />
      <circle cx="24" cy="10" r="2.2" fill="#FBBF24" />
    </svg>
  );
}

export function StatusBadge({ status, lang }: { status: string; lang: LanguageCode }) {
  const key = status.toLowerCase();
  const cfg = STATUS_REGISTRY[key] ?? {
    labelEn: status.replaceAll("_", " "),
    labelHi: status,
    badgeClass: "bg-slate-100 text-slate-800 border-slate-300 dark:bg-slate-800 dark:text-slate-100",
    symbol: "•",
  };
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-semibold tracking-tight ${cfg.badgeClass}`}
    >
      <span aria-hidden="true">{cfg.symbol}</span>
      <span>{lang === "hi" ? cfg.labelHi : cfg.labelEn}</span>
    </span>
  );
}

export function StatCard({
  label,
  value,
  hint,
  tone = "navy",
}: {
  label: string;
  value: string | number;
  hint?: string;
  tone?: "navy" | "emerald" | "amber" | "crimson";
}) {
  const borderAccent =
    tone === "emerald"
      ? "border-l-emerald-700"
      : tone === "amber"
      ? "border-l-amber-600"
      : tone === "crimson"
      ? "border-l-red-700"
      : "border-l-[#0F2942] dark:border-l-amber-500";
  return (
    <div
      className={`rounded-lg border border-slate-200 border-l-4 ${borderAccent} bg-white p-4 shadow-xs dark:border-slate-800 dark:bg-[#111C2E]`}
    >
      <div className="text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
        {label}
      </div>
      <div className="mt-1.5 text-2xl font-bold tabular-nums text-slate-900 dark:text-slate-50">
        {value}
      </div>
      {hint ? <div className="mt-1 text-xs text-slate-600 dark:text-slate-400">{hint}</div> : null}
    </div>
  );
}

export function InstitutionalBanner({ lang }: { lang: LanguageCode }) {
  return (
    <div
      role="status"
      className="border-b border-amber-400/70 bg-amber-50 px-4 py-2 text-center text-xs font-semibold text-amber-950 dark:border-amber-700/60 dark:bg-amber-950/60 dark:text-amber-100"
    >
      {tCommon(lang, "demoBanner")}
    </div>
  );
}

export function PortalShell({
  portal,
  portalBadge,
  lang,
  onToggleLang,
  darkMode,
  onToggleTheme,
  navItems,
  activeTab,
  onSelectTab,
  userEmail,
  onSignOut,
  onRefresh,
  lastSyncedAt,
  headerRight,
  children,
}: {
  portal: PortalKind;
  portalBadge: string;
  lang: LanguageCode;
  onToggleLang: () => void;
  darkMode: boolean;
  onToggleTheme: () => void;
  navItems: Array<{ id: string; labelEn: string; labelHi: string }>;
  activeTab: string;
  onSelectTab: (id: string) => void;
  userEmail?: string | null;
  onSignOut?: () => void;
  onRefresh?: () => void;
  lastSyncedAt?: string | null;
  headerRight?: React.ReactNode;
  children: React.ReactNode;
}) {
  const accentTag =
    portal === "admin"
      ? "bg-amber-500/20 text-amber-200 border-amber-400/40"
      : portal === "scrutiny"
      ? "bg-sky-500/20 text-sky-100 border-sky-400/40"
      : "bg-emerald-500/20 text-emerald-100 border-emerald-400/40";

  return (
    <div className={darkMode ? "dark" : ""}>
      <div className="min-h-screen bg-[#F8FAFC] text-slate-900 dark:bg-[#09111E] dark:text-slate-100">
        <a
          href="#dbes-main-content"
          className="sr-only focus:not-sr-only focus:absolute focus:left-2 focus:top-2 focus:z-50 focus:rounded focus:bg-[#0F2942] focus:px-3 focus:py-2 focus:text-white"
        >
          Skip to main content
        </a>
        <InstitutionalBanner lang={lang} />
        <header className="border-b border-slate-800 bg-[#0F2942] text-white shadow-sm">
          <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-4 px-4 py-3.5 sm:px-6">
            <div className="flex items-center gap-3">
              <DbesCrestSvg />
              <div>
                <div className="flex flex-wrap items-center gap-2">
                  <span className="text-base font-bold tracking-tight sm:text-lg">
                    {COMMON_STRINGS[lang].brandTitle}
                  </span>
                  <span className={`rounded border px-2 py-0.5 text-[11px] font-semibold uppercase tracking-wide ${accentTag}`}>
                    {portalBadge}
                  </span>
                </div>
                <p className="text-xs text-slate-300">{COMMON_STRINGS[lang].brandSubtitle}</p>
              </div>
            </div>

            <div className="flex w-full flex-wrap items-center gap-2 sm:w-auto sm:justify-end">
              {headerRight}
              {onRefresh ? (
                <button
                  type="button"
                  onClick={onRefresh}
                  title={lastSyncedAt ? `Last synced: ${lastSyncedAt}` : "Sync live data"}
                  className="inline-flex shrink-0 items-center gap-1.5 rounded-md border border-emerald-400/50 bg-emerald-950/60 px-2.5 py-1.5 text-xs font-semibold text-emerald-100 transition hover:bg-emerald-900"
                >
                  <span aria-hidden="true">↻</span>
                  <span>{lang === "hi" ? "सिंक" : "Live Sync"}</span>
                  {lastSyncedAt ? (
                    <span className="hidden text-[10px] opacity-85 sm:inline">• {lastSyncedAt}</span>
                  ) : null}
                </button>
              ) : null}
              <button
                type="button"
                onClick={onToggleLang}
                className="shrink-0 rounded-md border border-slate-500/70 bg-slate-800/70 px-3 py-1.5 text-xs font-semibold text-white transition hover:bg-slate-700"
              >
                {tCommon(lang, "languageToggle")}
              </button>
              <button
                type="button"
                onClick={onToggleTheme}
                aria-label="Toggle color theme"
                className="shrink-0 rounded-md border border-slate-500/70 bg-slate-800/70 px-3 py-1.5 text-xs font-semibold text-white transition hover:bg-slate-700"
              >
                {darkMode ? tCommon(lang, "themeLight") : tCommon(lang, "themeDark")}
              </button>
              {userEmail && onSignOut ? (
                <div className="flex items-center gap-2 rounded-md border border-slate-600 bg-slate-900/60 px-2.5 py-1 text-xs">
                  <span className="max-w-[160px] truncate text-slate-200">{userEmail}</span>
                  <button
                    type="button"
                    onClick={onSignOut}
                    className="rounded bg-red-700 px-2 py-0.5 font-semibold text-white hover:bg-red-600"
                  >
                    {tCommon(lang, "signOut")}
                  </button>
                </div>
              ) : null}
            </div>
          </div>

          <nav aria-label="Primary navigation" className="border-t border-slate-700/80 bg-[#163452]">
            <div className="mx-auto flex max-w-7xl flex-wrap gap-1 px-4 py-1.5 sm:flex-nowrap sm:overflow-x-auto sm:px-6">
              {navItems.map((item) => {
                const active = item.id === activeTab;
                return (
                  <button
                    key={item.id}
                    type="button"
                    onClick={() => onSelectTab(item.id)}
                    className={`whitespace-nowrap rounded-md px-3 py-1.5 text-xs font-semibold transition sm:text-sm ${
                      active
                        ? "bg-white text-[#0F2942] shadow-xs"
                        : "text-slate-200 hover:bg-white/10 hover:text-white"
                    }`}
                  >
                    {lang === "hi" ? item.labelHi : item.labelEn}
                  </button>
                );
              })}
            </div>
          </nav>
        </header>

        <main id="dbes-main-content" className="mx-auto max-w-7xl px-4 py-6 sm:px-6">
          {children}
        </main>
      </div>
    </div>
  );
}
