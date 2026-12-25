"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import {
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  GitCompareArrows,
  TrendingUp,
} from "lucide-react";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { AppShell } from "@/components/AppShell";
import { LandingPage } from "@/components/LandingPage";
import { useAuth } from "@/lib/auth";
import { apiFetch, fmtUsd, OverviewData } from "@/lib/api";

export default function HomePage() {
  const { user, loading, fundCode } = useAuth();
  const [data, setData] = useState<OverviewData | null>(null);
  const [err, setErr] = useState("");
  const [hasToken, setHasToken] = useState(false);

  useEffect(() => {
    setHasToken(Boolean(localStorage.getItem("pacioli_token")));
  }, []);

  useEffect(() => {
    if (!user) return;
    let cancelled = false;
    setErr("");
    apiFetch<OverviewData>(`/overview?fund_code=${fundCode}`)
      .then((res) => {
        if (!cancelled) setData(res);
      })
      .catch((e) => {
        if (!cancelled) setErr(e.message);
      });
    return () => {
      cancelled = true;
    };
  }, [user, fundCode]);

  // Avoid flashing dark landing page to already-authenticated users during /auth/me check
  if (!user && loading && hasToken) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[#F4F7FB]">
        <div className="flex items-center gap-3 text-sm font-medium text-slate-600">
          <div className="h-4 w-4 animate-spin rounded-full border-2 border-navy-900 border-t-transparent" />
          Loading Pacioli workspace...
        </div>
      </div>
    );
  }

  // Show the Linear-style public landing page immediately for signed-out visitors
  if (!user) {
    return <LandingPage />;
  }

  const breakChartData = data
    ? Object.entries(data.break_breakdown).map(([type, count]) => ({
        type: type.replace("MISSING_IN_", "MISS_"),
        count,
      }))
    : [];

  return (
    <AppShell
      title="Executive Operations Overview"
      subtitle={
        data
          ? `${data.fund.name} · As-of ${data.as_of_date} · ${data.total_trades.toLocaleString()} settled trades`
          : "Loading live portfolio & reconciliation telemetry..."
      }
    >
      {err && (
        <div className="mb-4 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
          {err}
        </div>
      )}

      {data && (
        <div className="space-y-6">
          {/* KPI Strip */}
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
              <div className="flex items-center justify-between text-xs font-medium text-slate-500">
                <span>Net Asset Value</span>
                <TrendingUp className="h-4 w-4 text-teal-600" />
              </div>
              <div className="mt-2 text-2xl font-bold tracking-tight text-navy-950 tabular-nums">
                {fmtUsd(data.nav)}
              </div>
              <div className="mt-1 text-xs text-slate-500 tabular-nums">
                Daily P&amp;L:{" "}
                <span className={data.daily_pnl >= 0 ? "font-semibold text-teal-700" : "font-semibold text-rose-600"}>
                  {data.daily_pnl >= 0 ? "+" : ""}
                  {fmtUsd(data.daily_pnl)}
                </span>{" "}
                · Cash {data.cash_pct.toFixed(1)}%
              </div>
            </div>

            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
              <div className="flex items-center justify-between text-xs font-medium text-slate-500">
                <span>Recon Match Rate</span>
                <CheckCircle2 className="h-4 w-4 text-emerald-600" />
              </div>
              <div className="mt-2 text-2xl font-bold tracking-tight text-navy-950 tabular-nums">
                {data.latest_match_rate_pct.toFixed(2)}%
              </div>
              <div className="mt-1 text-xs text-slate-500">
                Last run completed in{" "}
                <span className="font-mono font-semibold text-navy-800">
                  {data.last_recon_duration_ms}ms
                </span>
              </div>
            </div>

            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
              <div className="flex items-center justify-between text-xs font-medium text-slate-500">
                <span>Open Exceptions</span>
                <GitCompareArrows className="h-4 w-4 text-amber-600" />
              </div>
              <div className="mt-2 text-2xl font-bold tracking-tight text-navy-950 tabular-nums">
                {data.open_breaks}
              </div>
              <div className="mt-1 text-xs text-slate-500 tabular-nums">
                Exposure{" "}
                <span className="font-semibold text-rose-700">
                  {fmtUsd(data.open_break_notional)}
                </span>{" "}
                · {data.pending_approvals} pending approval
              </div>
            </div>

            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
              <div className="flex items-center justify-between text-xs font-medium text-slate-500">
                <span>Compliance Alerts</span>
                <AlertTriangle className="h-4 w-4 text-rose-600" />
              </div>
              <div className="mt-2 text-2xl font-bold tracking-tight text-navy-950 tabular-nums">
                {data.active_compliance_alerts}
              </div>
              <div className="mt-1 text-xs text-slate-500 tabular-nums">
                1D 95% VaR:{" "}
                <span className="font-semibold text-navy-900">
                  -{data.var_95_hist_pct.toFixed(2)}%
                </span>{" "}
                ({fmtUsd(data.var_95_hist_usd)})
              </div>
            </div>
          </div>

          {/* Charts Row */}
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm lg:col-span-2">
              <div className="mb-4 flex items-center justify-between">
                <div>
                  <h2 className="text-sm font-semibold text-navy-900">
                    60-Day NAV vs. {data.fund.benchmark_symbol} Benchmark
                  </h2>
                  <p className="text-xs text-slate-500">
                    Sharpe Ratio: {data.sharpe_ratio.toFixed(2)} (Rf = 4.25%)
                  </p>
                </div>
                <Link
                  href="/risk"
                  className="flex items-center gap-1 text-xs font-semibold text-navy-700 hover:underline"
                >
                  Full Risk View <ArrowRight className="h-3.5 w-3.5" />
                </Link>
              </div>
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart data={data.nav_series_preview}>
                    <defs>
                      <linearGradient id="navFill" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="5%" stopColor="#1D4E89" stopOpacity={0.22} />
                        <stop offset="95%" stopColor="#1D4E89" stopOpacity={0} />
                      </linearGradient>
                    </defs>
                    <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                    <XAxis dataKey="date" tick={{ fontSize: 10 }} tickFormatter={(v) => v.slice(5)} />
                    <YAxis tick={{ fontSize: 10 }} domain={["auto", "auto"]} tickFormatter={(v) => `$${(v / 1e6).toFixed(1)}M`} />
                    <Tooltip formatter={(val: number) => fmtUsd(val)} />
                    <Area type="monotone" dataKey="nav" name="Fund NAV" stroke="#0B2545" strokeWidth={2} fill="url(#navFill)" />
                    <Area type="monotone" dataKey="benchmark_norm" name={data.fund.benchmark_symbol} stroke="#0D9488" strokeWidth={1.5} strokeDasharray="4 4" fill="none" />
                  </AreaChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
              <div className="mb-4 flex items-center justify-between">
                <div>
                  <h2 className="text-sm font-semibold text-navy-900">
                    Exceptions by Type
                  </h2>
                  <p className="text-xs text-slate-500">
                    {data.resolved_breaks} resolved / waived
                  </p>
                </div>
                <Link
                  href="/reconciliation"
                  className="flex items-center gap-1 text-xs font-semibold text-navy-700 hover:underline"
                >
                  Queue <ArrowRight className="h-3.5 w-3.5" />
                </Link>
              </div>
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={breakChartData} layout="vertical" margin={{ left: 10, right: 12 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                    <XAxis type="number" tick={{ fontSize: 10 }} />
                    <YAxis type="category" dataKey="type" tick={{ fontSize: 9.5 }} width={105} />
                    <Tooltip />
                    <Bar dataKey="count" fill="#D97706" radius={[0, 4, 4, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>

          {/* Alerts + Recent Audit */}
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
              <h2 className="mb-3 text-sm font-semibold text-navy-900">
                Active Compliance Breaches
              </h2>
              {data.top_alerts.length === 0 ? (
                <div className="rounded-lg bg-emerald-50 p-4 text-xs font-medium text-emerald-800">
                  All IPS-2026 compliance limits are satisfied.
                </div>
              ) : (
                <div className="space-y-2.5">
                  {data.top_alerts.map((a) => (
                    <div
                      key={a.id}
                      className="rounded-lg border border-rose-200 bg-rose-50/60 p-3"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-xs font-bold text-rose-900">
                          {a.subject}
                        </span>
                        <span className="rounded bg-rose-700 px-1.5 py-0.5 font-mono text-[10px] font-semibold text-white">
                          {a.severity} · {a.policy_ref}
                        </span>
                      </div>
                      <p className="mt-1 text-xs text-rose-800">{a.message}</p>
                    </div>
                  ))}
                </div>
              )}
            </div>

            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
              <div className="mb-3 flex items-center justify-between">
                <h2 className="text-sm font-semibold text-navy-900">
                  Recent Immutable Audit Events
                </h2>
                <Link
                  href="/audit"
                  className="text-xs font-semibold text-navy-700 hover:underline"
                >
                  View all
                </Link>
              </div>
              <div className="divide-y divide-slate-100">
                {data.recent_audit.map((ev) => (
                  <div key={ev.id} className="py-2.5">
                    <div className="flex items-center justify-between gap-2">
                      <span className="rounded bg-slate-100 px-1.5 py-0.5 font-mono text-[10px] font-semibold text-navy-800">
                        {ev.event_type}
                      </span>
                      <span className="font-mono text-[10px] text-slate-500">
                        {ev.created_at.slice(0, 19).replace("T", " ")} UTC
                      </span>
                    </div>
                    <p className="mt-1 text-xs text-slate-700">{ev.summary}</p>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </div>
      )}
    </AppShell>
  );
}
