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
  MessageSquareText,
  ScrollText,
  ShieldCheck,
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

  useEffect(() => {
    if (!loading && !user) {
      router.replace("/login");
    }
  }, [loading, user, router]);

  useEffect(() => {
    if (!user) return;
    apiFetch<Fund[]>("/funds")
      .then((list) => {
        setFunds(list);
        if (list.length > 0 && !list.some((f) => f.code === fundCode)) {
          setFundCode(list[0].code);
        }
      })
      .catch(() => {});
  }, [user, fundCode, setFundCode]);

  if (loading || !user) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[#F4F7FB]">
        <div className="flex items-center gap-3 text-sm font-medium text-slate-600">
          <div className="h-4 w-4 animate-spin rounded-full border-2 border-navy-900 border-t-transparent" />
          Loading Clearline workspace...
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

  return (
    <div className="flex min-h-screen bg-[#F4F7FB]">
      {/* Institutional Navy Sidebar */}
      <aside className="fixed inset-y-0 left-0 z-30 flex w-60 flex-col bg-navy-950 text-slate-200">
        <div className="flex items-center gap-2.5 border-b border-white/10 px-5 py-5">
          <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-gradient-to-br from-teal-400 to-navy-700 shadow-sm">
            <ShieldCheck className="h-5 w-5 text-white" />
          </div>
          <div>
            <div className="text-base font-semibold tracking-tight text-white">
              Clearline
            </div>
            <div className="text-[10px] font-medium uppercase tracking-widest text-slate-400">
              Asset Ops & Risk
            </div>
          </div>
        </div>

        <nav className="flex-1 space-y-1 px-3 py-4">
          {NAV_ITEMS.map((item) => {
            const active = pathname === item.href;
            const Icon = item.icon;
            return (
              <Link
                key={item.href}
                href={item.href}
                className={`flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition ${
                  active
                    ? "bg-navy-700/80 text-white shadow-inner"
                    : "text-slate-300 hover:bg-white/5 hover:text-white"
                }`}
              >
                <Icon className="h-4 w-4 shrink-0" />
                {item.label}
              </Link>
            );
          })}
          <button
            onClick={() => setCopilotOpen(true)}
            className="mt-4 flex w-full items-center gap-3 rounded-lg border border-teal-400/25 bg-teal-500/10 px-3 py-2.5 text-sm font-medium text-teal-200 transition hover:bg-teal-500/20"
          >
            <MessageSquareText className="h-4 w-4 shrink-0" />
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
          <div className="mb-3 truncate text-[11px] text-slate-400">
            {user.email}
          </div>
          <button
            onClick={() => {
              logout();
              router.replace("/login");
            }}
            className="flex w-full items-center justify-center gap-2 rounded-lg bg-white/5 px-3 py-1.5 text-xs font-medium text-slate-300 transition hover:bg-white/10 hover:text-white"
          >
            <LogOut className="h-3.5 w-3.5" />
            Sign Out
          </button>
        </div>
      </aside>

      {/* Main Content */}
      <div className="flex flex-1 flex-col pl-60">
        <header className="sticky top-0 z-20 flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 bg-white/95 px-6 py-3.5 backdrop-blur">
          <div>
            <h1 className="text-lg font-semibold tracking-tight text-navy-900">
              {title}
            </h1>
            {subtitle && (
              <p className="text-xs text-slate-500">{subtitle}</p>
            )}
          </div>
          <div className="flex items-center gap-2.5">
            <div className="flex items-center gap-2 rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1.5">
              <FileSpreadsheet className="h-3.5 w-3.5 text-navy-700" />
              <select
                value={fundCode}
                onChange={(e) => setFundCode(e.target.value)}
                className="bg-transparent text-xs font-semibold text-navy-900 outline-none"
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

        <main className="mx-auto w-full max-w-[1440px] flex-1 p-6">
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
