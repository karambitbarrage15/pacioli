"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  Activity,
  FileSpreadsheet,
  GitCompareArrows,
  LayoutDashboard,
  LogOut,
  Menu,
  MessageSquareText,
  ScrollText,
  X,
} from "lucide-react";
import { useAuth } from "@/lib/auth";
import { apiFetch, Fund } from "@/lib/api";
import { ExportButtons } from "@/components/ExportButtons";
import { CopilotDrawer } from "@/components/CopilotDrawer";

const NAV_ITEMS = [
  { href: "/", label: "Overview", icon: LayoutDashboard },
  { href: "/reconciliation", label: "Reconciliation", icon: GitCompareArrows },
  { href: "/risk", label: "Risk & Compliance", icon: Activity },
  { href: "/audit", label: "Audit Trail", icon: ScrollText },
];

export function BrandMark({ size = 18 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" aria-hidden="true">
      <rect x="2.5" y="2.5" width="19" height="19" rx="5" stroke="currentColor" strokeWidth="1.5" strokeOpacity="0.9" />
      <path d="M8 15.5L11 12.5L13.5 14.5L16.5 9" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" />
      <line x1="8" y1="8.5" x2="11.5" y2="8.5" stroke="currentColor" strokeWidth="1.4" strokeLinecap="round" strokeOpacity="0.45" />
    </svg>
  );
}

export function AppShell({
  title,
  subtitle,
  children,
}: {
  title: string;
  subtitle?: string;
  children: React.ReactNode;
}) {
  const { user, loading, fundCode, setFundCode, logout } = useAuth();
  const pathname = usePathname();
  const router = useRouter();
  const [funds, setFunds] = useState<Fund[]>([]);
  const [copilotOpen, setCopilotOpen] = useState(false);
  const [mobileNavOpen, setMobileNavOpen] = useState(false);

  useEffect(() => {
    if (!loading && !user) {
      router.replace("/login");
    }
  }, [loading, user, router]);

  useEffect(() => {
    if (!user) return;
    let cancelled = false;
    apiFetch<Fund[]>("/funds")
      .then((list) => {
        if (cancelled) return;
        setFunds(list);
        if (list.length > 0 && !list.some((f) => f.code === fundCode)) {
          setFundCode(list[0].code);
        }
      })
      .catch(() => {});
    return () => {
      cancelled = true;
    };
    // Fetch funds once per authenticated user session
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [user]);

  useEffect(() => {
    setMobileNavOpen(false);
  }, [pathname]);

  if (loading || !user) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[#F4F7FB]">
        <div className="flex items-center gap-3 text-sm font-medium text-slate-600">
          <div className="h-4 w-4 animate-spin rounded-full border-2 border-navy-900 border-t-transparent" />
          Loading Pacioli workspace...
        </div>
      </div>
    );
  }

  const roleBadgeColor =
    user.role === "MANAGER"
      ? "bg-teal-500/20 text-teal-200 border-teal-400/30"
      : user.role === "ANALYST"
      ? "bg-sky-500/20 text-sky-200 border-sky-400/30"
      : "bg-amber-500/20 text-amber-200 border-amber-400/30";

  const sidebarContent = (
    <>
      <div className="flex items-center justify-between border-b border-white/10 px-5 py-5">
        <div className="flex items-center gap-2.5 text-white">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg border border-white/15 bg-white/5">
            <BrandMark size={18} />
          </div>
          <div>
            <div className="text-sm font-semibold tracking-tight text-white">
              Pacioli
            </div>
            <div className="text-[10px] font-medium uppercase tracking-widest text-slate-300">
              Fund Ops &amp; Risk
            </div>
          </div>
        </div>
        <button
          type="button"
          onClick={() => setMobileNavOpen(false)}
          aria-label="Close navigation menu"
          className="rounded p-1 text-slate-300 hover:bg-white/10 lg:hidden"
        >
          <X className="h-4 w-4" />
        </button>
      </div>

      <nav aria-label="Primary navigation" className="flex-1 space-y-1 px-3 py-4">
        {NAV_ITEMS.map((item) => {
          const active = pathname === item.href;
          const Icon = item.icon;
          return (
            <Link
              key={item.href}
              href={item.href}
              aria-current={active ? "page" : undefined}
              className={`flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-400 ${
                active
                  ? "bg-navy-700/80 text-white shadow-inner"
                  : "text-slate-300 hover:bg-white/5 hover:text-white"
              }`}
            >
              <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
              {item.label}
            </Link>
          );
        })}
        <button
          type="button"
          onClick={() => {
            setMobileNavOpen(false);
            setCopilotOpen(true);
          }}
          className="mt-4 flex w-full items-center gap-3 rounded-lg border border-teal-400/25 bg-teal-500/10 px-3 py-2.5 text-sm font-medium text-teal-200 transition hover:bg-teal-500/20 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-400"
        >
          <MessageSquareText className="h-4 w-4 shrink-0" aria-hidden="true" />
          Policy Copilot
        </button>
      </nav>

      <div className="border-t border-white/10 p-4">
        <div className="mb-2 flex items-center justify-between gap-2">
          <div className="truncate text-xs font-medium text-white">
            {user.full_name}
          </div>
          <span
            className={`rounded border px-1.5 py-0.5 text-[10px] font-semibold tracking-wide ${roleBadgeColor}`}
          >
            {user.role}
          </span>
        </div>
        <div className="mb-3 truncate text-[11px] text-slate-300">
          {user.email}
        </div>
        <button
          type="button"
          onClick={() => {
            logout();
            router.replace("/login");
          }}
          className="flex w-full items-center justify-center gap-2 rounded-lg bg-white/5 px-3 py-1.5 text-xs font-medium text-slate-200 transition hover:bg-white/10 hover:text-white focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-400"
        >
          <LogOut className="h-3.5 w-3.5" aria-hidden="true" />
          Sign Out
        </button>
      </div>
    </>
  );

  return (
    <div className="flex min-h-screen bg-[#F4F7FB]">
      {/* Desktop sidebar */}
      <aside className="fixed inset-y-0 left-0 z-30 hidden w-60 flex-col bg-navy-950 text-slate-200 lg:flex">
        {sidebarContent}
      </aside>

      {/* Mobile slide-over drawer */}
      {mobileNavOpen && (
        <div
          className="fixed inset-0 z-50 flex bg-slate-900/50 backdrop-blur-[1px] lg:hidden"
          onClick={(e) => {
            if (e.target === e.currentTarget) setMobileNavOpen(false);
          }}
        >
          <aside className="flex h-full w-64 flex-col bg-navy-950 text-slate-200 shadow-2xl">
            {sidebarContent}
          </aside>
        </div>
      )}

      {/* Main Content */}
      <div className="flex flex-1 flex-col lg:pl-60">
        <header className="sticky top-0 z-20 flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 bg-white/95 px-4 py-3 backdrop-blur sm:px-6">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => setMobileNavOpen(true)}
              aria-label="Open navigation menu"
              className="rounded-lg border border-slate-200 p-1.5 text-slate-700 hover:bg-slate-50 lg:hidden"
            >
              <Menu className="h-4 w-4" />
            </button>
            <div>
              <h1 className="text-base font-semibold tracking-tight text-navy-900 sm:text-lg">
                {title}
              </h1>
              {subtitle && (
                <p className="text-xs text-slate-500">{subtitle}</p>
              )}
            </div>
          </div>
          <div className="flex items-center gap-2.5">
            <div className="flex items-center gap-2 rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1.5">
              <FileSpreadsheet className="h-3.5 w-3.5 text-navy-700" aria-hidden="true" />
              <select
                value={fundCode}
                onChange={(e) => setFundCode(e.target.value)}
                className="bg-transparent text-xs font-semibold text-navy-900 focus-visible:outline-none"
                aria-label="Select fund"
              >
                {(funds.length > 0
                  ? funds
                  : [{ code: "FT-USCORE", name: "US Core Equity Growth Fund" }]
                ).map((f) => (
                  <option key={f.code} value={f.code}>
                    {f.code}
                  </option>
                ))}
              </select>
            </div>
            <ExportButtons fundCode={fundCode} />
          </div>
        </header>

        <main className="mx-auto w-full max-w-[1440px] flex-1 p-4 sm:p-6">
          {children}
        </main>
      </div>

      <CopilotDrawer
        open={copilotOpen}
        onClose={() => setCopilotOpen(false)}
        fundCode={fundCode}
      />
    </div>
  );
}
