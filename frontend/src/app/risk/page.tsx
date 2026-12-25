"use client";

import React, { useEffect, useState } from "react";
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
import { AlertTriangle, Info } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { useAuth } from "@/lib/auth";
import { apiFetch, fmtUsd, RiskSnapshot } from "@/lib/api";

export default function RiskPage() {
  const { user, fundCode } = useAuth();
  const [data, setData] = useState<RiskSnapshot | null>(null);
  const [err, setErr] = useState("");

  useEffect(() => {
    if (!user) return;
    let cancelled = false;
    setErr("");
    apiFetch<RiskSnapshot>(`/risk/${fundCode}`)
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

  const sectorData = data
    ? Object.entries(data.sector_exposure).map(([sector, pct]) => ({
        sector,
        pct,
      }))
    : [];

  return (
    <AppShell
      title="Portfolio Risk & IPS Compliance"
      subtitle={
        data
          ? `${data.fund_name} · Benchmark: ${data.benchmark_symbol} · As-of ${data.as_of_date}`
          : "Computing Value-at-Risk, drawdowns, and compliance rules..."
      }
    >
      {err && (
        <div className="mb-4 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-xs text-rose-700">
          {err}
        </div>
      )}

      {data && (
        <div className="space-y-6">
          {/* Quant Risk KPI Strip */}
          <div className="grid grid-cols-2 gap-4 md:grid-cols-3 xl:grid-cols-6">
            {[
              { label: "Ann. Volatility", val: `${data.annualized_volatility_pct.toFixed(2)}%` },
              { label: "Sharpe Ratio", val: data.sharpe_ratio.toFixed(2) },
              { label: `Beta vs ${data.benchmark_symbol}`, val: data.beta.toFixed(2) },
              { label: "Max Drawdown", val: `-${data.max_drawdown_pct.toFixed(2)}%`, red: true },
              { label: "1D 95% Hist VaR", val: `-${data.var_95_hist_pct.toFixed(2)}%`, sub: fmtUsd(data.var_95_hist_usd), red: true },
              { label: "1D 95% MC VaR", val: `-${data.var_95_mc_pct.toFixed(2)}%`, sub: fmtUsd(data.var_95_mc_usd), red: true },
            ].map((k) => (
              <div key={k.label} className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
                <div className="text-[11px] font-medium text-slate-500">{k.label}</div>
                <div className={`mt-1 text-xl font-bold tabular-nums ${k.red ? "text-rose-700" : "text-navy-950"}`}>
                  {k.val}
                </div>
                {k.sub && <div className="mt-0.5 text-[11px] text-slate-500 tabular-nums">{k.sub}</div>}
              </div>
            ))}
          </div>

          {data.data_quality_notes.length > 0 && (
            <div className="flex items-start gap-2 rounded-lg border border-sky-200 bg-sky-50 px-3.5 py-2.5 text-xs text-sky-900">
              <Info className="mt-0.5 h-3.5 w-3.5 shrink-0" />
              <div>{data.data_quality_notes.join(" · ")}</div>
            </div>
          )}

          {/* Charts */}
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
              <h2 className="mb-3 text-sm font-semibold text-navy-900">
                1-Year Historical Drawdown Curve (%)
              </h2>
              <div className="h-60">
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart data={data.nav_series}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                    <XAxis dataKey="date" tick={{ fontSize: 10 }} tickFormatter={(v) => v.slice(5)} />
                    <YAxis tick={{ fontSize: 10 }} tickFormatter={(v) => `${v}%`} />
                    <Tooltip formatter={(v: number) => `${v.toFixed(2)}%`} />
                    <Area type="monotone" dataKey="drawdown_pct" stroke="#DC2626" fill="#FECACA" fillOpacity={0.55} />
                  </AreaChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
              <h2 className="mb-3 text-sm font-semibold text-navy-900">
                Daily Return Distribution (VaR 99%: -{data.var_99_hist_pct.toFixed(2)}%)
              </h2>
              <div className="h-60">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={data.return_histogram}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                    <XAxis dataKey="bin_label" tick={{ fontSize: 9 }} interval={2} />
                    <YAxis tick={{ fontSize: 10 }} />
                    <Tooltip />
                    <Bar dataKey="count" fill="#1D4E89" radius={[3, 3, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>

          {/* Compliance Breaches & Sector Exposure */}
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm lg:col-span-2">
              <div className="mb-3 flex items-center gap-2">
                <AlertTriangle className="h-4 w-4 text-rose-600" />
                <h2 className="text-sm font-semibold text-navy-900">
                  Compliance Rule Evaluations ({data.compliance_alerts.length} Active Breaches)
                </h2>
              </div>
              {data.compliance_alerts.length === 0 ? (
                <div className="rounded-lg bg-emerald-50 p-4 text-xs text-emerald-800">
                  No IPS-2026 limit breaches detected.
                </div>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-xs">
                    <thead className="border-b border-slate-200 text-left text-[10px] font-semibold uppercase text-slate-500">
                      <tr>
                        <th className="py-2 pr-3">Subject</th>
                        <th className="py-2 pr-3">Actual</th>
                        <th className="py-2 pr-3">Limit</th>
                        <th className="py-2 pr-3">Delta</th>
                        <th className="py-2 pr-3">Policy</th>
                        <th className="py-2">Severity</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100 tabular-nums">
                      {data.compliance_alerts.map((a) => (
                        <tr key={a.id}>
                          <td className="py-2.5 pr-3 font-bold text-navy-900">{a.subject}</td>
                          <td className="py-2.5 pr-3 font-mono text-rose-700">{Number(a.actual_pct).toFixed(2)}%</td>
                          <td className="py-2.5 pr-3 font-mono">{Number(a.threshold_pct).toFixed(2)}%</td>
                          <td className="py-2.5 pr-3 font-mono font-semibold text-rose-700">+{Number(a.delta_pct).toFixed(2)}%</td>
                          <td className="py-2.5 pr-3 font-mono text-[11px] text-slate-500">{a.policy_ref}</td>
                          <td className="py-2.5">
                            <span className="rounded bg-rose-100 px-1.5 py-0.5 text-[10px] font-bold text-rose-800">
                              {a.severity}
                            </span>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>

            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
              <h2 className="mb-1 text-sm font-semibold text-navy-900">
                Sector Exposure (% of NAV)
              </h2>
              <p className="mb-3 text-[10.5px] text-slate-500">
                Bar scale: 0% – 50% · IPS cap: 30%
              </p>
              <div className="space-y-2.5">
                {sectorData.map((s) => (
                  <div key={s.sector}>
                    <div className="mb-1 flex justify-between text-xs">
                      <span className="font-medium text-slate-700">{s.sector}</span>
                      <span className={`font-mono font-semibold tabular-nums ${s.pct > 30 ? "text-rose-700" : "text-navy-900"}`}>
                        {s.pct.toFixed(1)}%
                      </span>
                    </div>
                    <div className="h-2 w-full overflow-hidden rounded-full bg-slate-100">
                      <div
                        className={`h-full rounded-full ${s.pct > 30 ? "bg-rose-500" : "bg-navy-700"}`}
                        style={{ width: `${Math.min(s.pct * 2, 100)}%` }}
                      />
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </div>

          {/* Holdings Table */}
          <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">
            <div className="border-b border-slate-200 px-5 py-3.5">
              <h2 className="text-sm font-semibold text-navy-900">
                Portfolio Holdings Breakdown
              </h2>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="bg-slate-50 text-[10px] font-semibold uppercase text-slate-500">
                  <tr>
                    <th className="px-5 py-2.5">Symbol</th>
                    <th className="px-5 py-2.5">Name</th>
                    <th className="px-5 py-2.5">Sector</th>
                    <th className="px-5 py-2.5 text-right">Qty</th>
                    <th className="px-5 py-2.5 text-right">Price</th>
                    <th className="px-5 py-2.5 text-right">Market Value</th>
                    <th className="px-5 py-2.5 text-right">Weight</th>
                    <th className="px-5 py-2.5 text-right">Unrealized P&amp;L</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 tabular-nums">
                  {data.holdings.map((h) => {
                    const wt = Number(h.weight_pct);
                    const pnl = Number(h.unrealized_pnl);
                    return (
                      <tr key={h.symbol} className={wt > 10 ? "bg-rose-50/35" : ""}>
                        <td className="px-5 py-2.5 font-mono font-bold text-navy-900">{h.symbol}</td>
                        <td className="px-5 py-2.5 text-slate-700">{h.name}</td>
                        <td className="px-5 py-2.5 text-slate-500">{h.sector}</td>
                        <td className="px-5 py-2.5 text-right font-mono">{Number(h.quantity).toLocaleString()}</td>
                        <td className="px-5 py-2.5 text-right font-mono">${Number(h.last_price).toFixed(2)}</td>
                        <td className="px-5 py-2.5 text-right font-mono font-semibold">{fmtUsd(h.market_value)}</td>
                        <td className={`px-5 py-2.5 text-right font-mono font-semibold ${wt > 10 ? "text-rose-700" : "text-navy-900"}`}>
                          {wt.toFixed(2)}%
                        </td>
                        <td className={`px-5 py-2.5 text-right font-mono font-semibold ${pnl >= 0 ? "text-teal-700" : "text-rose-600"}`}>
                          {pnl >= 0 ? "+" : ""}
                          {fmtUsd(pnl)}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}
    </AppShell>
  );
}
