"use client";

import React, { useCallback, useEffect, useState } from "react";
import { Play, RefreshCw, Search } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { BreakDiffDrawer } from "@/components/BreakDiffDrawer";
import { useAuth } from "@/lib/auth";
import { apiFetch, fmtUsd, ReconBreakItem, ReconQueueResponse } from "@/lib/api";

const SEV_STYLE: Record<string, string> = {
  CRITICAL: "bg-rose-100 text-rose-800 border-rose-200",
  HIGH: "bg-amber-100 text-amber-800 border-amber-200",
  MEDIUM: "bg-sky-100 text-sky-800 border-sky-200",
  LOW: "bg-slate-100 text-slate-700 border-slate-200",
};

const STATUS_STYLE: Record<string, string> = {
  OPEN: "bg-rose-50 text-rose-700",
  PENDING_APPROVAL: "bg-amber-50 text-amber-700",
  RESOLVED: "bg-emerald-50 text-emerald-700",
  WAIVED: "bg-slate-100 text-slate-600",
};

const BREAK_LABEL: Record<string, string> = {
  PRICE_BREAK: "Price Break",
  QTY_BREAK: "Qty Break",
  DUPLICATE: "Duplicate",
  MISSING_IN_CUSTODIAN: "Missing (Custodian)",
  MISSING_IN_INTERNAL: "Missing (Internal)",
  SETTLEMENT_DELAY: "Settlement Delay",
};

export default function ReconciliationPage() {
  const { user, fundCode } = useAuth();
  const [data, setData] = useState<ReconQueueResponse | null>(null);
  const [breakType, setBreakType] = useState("");
  const [severity, setSeverity] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);
  const [selected, setSelected] = useState<ReconBreakItem | null>(null);
  const [busyAction, setBusyAction] = useState<"ingest" | "recon" | null>(null);
  const [loading, setLoading] = useState(false);
  const [notice, setNotice] = useState<{ kind: "success" | "error"; text: string } | null>(null);

  const load = useCallback(() => {
    if (!user) return;
    setLoading(true);
    const params = new URLSearchParams({
      fund_code: fundCode,
      page: String(page),
      page_size: "15",
    });
    if (breakType) params.set("break_type", breakType);
    if (severity) params.set("severity", severity);
    if (statusFilter) params.set("status", statusFilter);
    if (search.trim()) params.set("search", search.trim());

    apiFetch<ReconQueueResponse>(`/recon/breaks?${params.toString()}`)
      .then(setData)
      .catch((e) => setNotice({ kind: "error", text: e.message || "Failed to load breaks" }))
      .finally(() => setLoading(false));
  }, [user, fundCode, page, breakType, severity, statusFilter, search]);

  useEffect(() => {
    load();
  }, [load]);

  const runRecon = async () => {
    setBusyAction("recon");
    setNotice(null);
    try {
      const res = await apiFetch<{ match_rate_pct: string; break_count: number; duration_ms: number }>(
        "/recon/run",
        { method: "POST", body: JSON.stringify({ fund_code: fundCode }) }
      );
      setNotice({
        kind: "success",
        text: `Reconciliation completed in ${res.duration_ms}ms — Match rate: ${Number(res.match_rate_pct).toFixed(2)}% (${res.break_count} breaks checked).`,
      });
      load();
    } catch (e) {
      setNotice({ kind: "error", text: e instanceof Error ? e.message : "Reconciliation failed" });
    } finally {
      setBusyAction(null);
    }
  };

  const ingestBatch = async () => {
    setBusyAction("ingest");
    setNotice(null);
    try {
      const seed = Math.floor(Date.now() / 1000) % 10000;
      const b = await apiFetch<{ id: string; processed_records: number; rejected_records: number }>(
        "/ingest/trigger",
        {
          method: "POST",
          body: JSON.stringify({ fund_code: fundCode, trade_count: 250, seed }),
        }
      );
      setNotice({
        kind: "success",
        text: `Batch ${b.id} ingested ${b.processed_records} records (${b.rejected_records} malformed routed to dead-letter log). Click Run Reconciliation to match.`,
      });
    } catch (e) {
      setNotice({ kind: "error", text: e instanceof Error ? e.message : "Ingestion failed" });
    } finally {
      setBusyAction(null);
    }
  };

  const hasActiveFilters = Boolean(breakType || severity || statusFilter || search.trim());
  const clearFilters = () => {
    setBreakType("");
    setSeverity("");
    setStatusFilter("");
    setSearch("");
    setPage(1);
  };

  const totalPages = data ? Math.max(Math.ceil(data.total / data.page_size), 1) : 1;

  return (
    <AppShell
      title="Trade Reconciliation Queue"
      subtitle="3-pass Decimal matching engine with maker-checker RBAC controls"
    >
      <div className="space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            <div className="rounded-lg border border-slate-200 bg-white px-4 py-2.5">
              <div className="text-[10px] font-semibold uppercase text-slate-500">Open</div>
              <div className="text-lg font-bold text-rose-700 tabular-nums">
                {data?.summary.open_count ?? 0}
              </div>
            </div>
            <div className="rounded-lg border border-slate-200 bg-white px-4 py-2.5">
              <div className="text-[10px] font-semibold uppercase text-slate-500">Pending Checker</div>
              <div className="text-lg font-bold text-amber-700 tabular-nums">
                {data?.summary.pending_approval_count ?? 0}
              </div>
            </div>
            <div className="rounded-lg border border-slate-200 bg-white px-4 py-2.5">
              <div className="text-[10px] font-semibold uppercase text-slate-500">
                Resolved {data?.summary.waived_count ? `(incl. ${data.summary.waived_count} waived)` : ""}
              </div>
              <div className="text-lg font-bold text-emerald-700 tabular-nums">
                {(data?.summary.resolved_count ?? 0) + (data?.summary.waived_count ?? 0)}
              </div>
            </div>
            <div className="rounded-lg border border-slate-200 bg-white px-4 py-2.5">
              <div className="text-[10px] font-semibold uppercase text-slate-500">Filtered Exposure</div>
              <div className="text-lg font-bold text-navy-900 tabular-nums">
                {fmtUsd(data?.summary.filtered_total_notional ?? 0, true)}
              </div>
            </div>
          </div>

          {user?.role !== "AUDITOR" && (
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={ingestBatch}
                disabled={busyAction !== null}
                className="flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-semibold text-navy-900 hover:bg-slate-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-navy-700/50 disabled:opacity-50"
              >
                <RefreshCw className={`h-3.5 w-3.5 ${busyAction === "ingest" ? "animate-spin" : ""}`} aria-hidden="true" />
                {busyAction === "ingest" ? "Ingesting..." : "Ingest Feed (+250)"}
              </button>
              <button
                type="button"
                onClick={runRecon}
                disabled={busyAction !== null}
                className="flex items-center gap-1.5 rounded-lg bg-navy-900 px-3.5 py-2 text-xs font-semibold text-white hover:bg-navy-800 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-navy-700/60 disabled:opacity-50"
              >
                <Play className="h-3.5 w-3.5" aria-hidden="true" />
                {busyAction === "recon" ? "Running..." : "Run Reconciliation"}
              </button>
            </div>
          )}
        </div>

        {notice && (
          <div
            role={notice.kind === "error" ? "alert" : "status"}
            className={`flex items-center justify-between gap-3 rounded-lg border px-4 py-2.5 text-xs font-medium ${
              notice.kind === "error"
                ? "border-rose-200 bg-rose-50 text-rose-800"
                : "border-teal-200 bg-teal-50 text-teal-900"
            }`}
          >
            <span>{notice.text}</span>
            <button
              type="button"
              onClick={() => setNotice(null)}
              aria-label="Dismiss message"
              className="text-xs font-bold opacity-70 hover:opacity-100"
            >
              ×
            </button>
          </div>
        )}

        <div className="flex flex-wrap items-center gap-2.5 rounded-xl border border-slate-200 bg-white p-3 shadow-sm">
          <div className="relative min-w-[200px] flex-1">
            <Search className="absolute left-2.5 top-2 h-3.5 w-3.5 text-slate-500" aria-hidden="true" />
            <input
              value={search}
              onChange={(e) => {
                setSearch(e.target.value);
                setPage(1);
              }}
              aria-label="Search reconciliation breaks"
              placeholder="Search trade ID or detail..."
              className="w-full rounded-lg border border-slate-200 py-1.5 pl-8 pr-3 text-xs focus-visible:border-navy-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-navy-700/30"
            />
          </div>
          <select
            value={breakType}
            onChange={(e) => {
              setBreakType(e.target.value);
              setPage(1);
            }}
            aria-label="Filter by break type"
            className="rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1.5 text-xs focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-navy-700/40"
          >
            <option value="">All Break Types</option>
            <option value="PRICE_BREAK">Price Break</option>
            <option value="QTY_BREAK">Qty Break</option>
            <option value="DUPLICATE">Duplicate</option>
            <option value="MISSING_IN_CUSTODIAN">Missing (Custodian)</option>
            <option value="MISSING_IN_INTERNAL">Missing (Internal)</option>
            <option value="SETTLEMENT_DELAY">Settlement Delay</option>
          </select>
          <select
            value={severity}
            onChange={(e) => {
              setSeverity(e.target.value);
              setPage(1);
            }}
            aria-label="Filter by severity"
            className="rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1.5 text-xs focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-navy-700/40"
          >
            <option value="">All Severities</option>
            <option value="CRITICAL">Critical</option>
            <option value="HIGH">High</option>
            <option value="MEDIUM">Medium</option>
            <option value="LOW">Low</option>
          </select>
          <select
            value={statusFilter}
            onChange={(e) => {
              setStatusFilter(e.target.value);
              setPage(1);
            }}
            aria-label="Filter by status"
            className="rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1.5 text-xs focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-navy-700/40"
          >
            <option value="">All Statuses</option>
            <option value="OPEN">Open</option>
            <option value="PENDING_APPROVAL">Pending Approval</option>
            <option value="RESOLVED">Resolved</option>
            <option value="WAIVED">Waived</option>
          </select>
          {hasActiveFilters && (
            <button
              type="button"
              onClick={clearFilters}
              className="rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs font-medium text-slate-600 hover:bg-slate-50 hover:text-navy-900"
            >
              Reset
            </button>
          )}
        </div>

        <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-200 bg-slate-50 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                <tr>
                  <th className="px-4 py-3">ID</th>
                  <th className="px-4 py-3">Trade Ref</th>
                  <th className="px-4 py-3">Symbol</th>
                  <th className="px-4 py-3">Type</th>
                  <th className="px-4 py-3">Severity</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3 text-right">Notional Diff</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {loading && !data && (
                  <tr>
                    <td colSpan={7} className="px-4 py-8 text-center text-xs text-slate-500">
                      Loading reconciliation breaks...
                    </td>
                  </tr>
                )}
                {data?.items.map((b) => (
                  <tr
                    key={b.id}
                    tabIndex={0}
                    role="button"
                    aria-label={`Inspect break #${b.id} ${b.symbol} ${BREAK_LABEL[b.break_type] || b.break_type}`}
                    onClick={() => setSelected(b)}
                    onKeyDown={(e) => {
                      if (e.key === "Enter" || e.key === " ") {
                        e.preventDefault();
                        setSelected(b);
                      }
                    }}
                    className="cursor-pointer transition hover:bg-sky-50/50 focus-visible:bg-sky-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-navy-700/50"
                  >
                    <td className="px-4 py-3 font-mono font-semibold text-navy-900">
                      #{b.id}
                    </td>
                    <td className="px-4 py-3 font-mono text-[11px] text-slate-600">
                      {b.external_trade_id}
                    </td>
                    <td className="px-4 py-3 font-bold text-navy-900">{b.symbol}</td>
                    <td className="px-4 py-3 text-[11.5px] font-medium text-slate-700">
                      {BREAK_LABEL[b.break_type] || b.break_type}
                    </td>
                    <td className="px-4 py-3">
                      <span className={`rounded border px-2 py-0.5 text-[10px] font-bold ${SEV_STYLE[b.severity] || ""}`}>
                        {b.severity}
                      </span>
                    </td>
                    <td className="px-4 py-3">
                      <span className={`rounded px-2 py-0.5 text-[10px] font-semibold ${STATUS_STYLE[b.status] || ""}`}>
                        {b.status.replaceAll("_", " ")}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-right font-mono font-semibold text-navy-900 tabular-nums">
                      {fmtUsd(b.notional_diff, true)}
                    </td>
                  </tr>
                ))}
                {data && data.items.length === 0 && (
                  <tr>
                    <td colSpan={7} className="px-4 py-8 text-center text-xs text-slate-500">
                      <span>No reconciliation breaks match your current filters.</span>
                      {hasActiveFilters && (
                        <button
                          type="button"
                          onClick={clearFilters}
                          className="ml-2 font-semibold text-navy-700 underline"
                        >
                          Reset filters
                        </button>
                      )}
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
          <div className="flex items-center justify-between border-t border-slate-200 bg-slate-50 px-4 py-2.5 text-xs text-slate-600">
            <span>
              Page {page} of {totalPages} · {data?.total ?? 0} total breaks
            </span>
            <div className="flex gap-2">
              <button
                type="button"
                onClick={() => setPage((p) => Math.max(p - 1, 1))}
                disabled={page <= 1}
                className="rounded border border-slate-300 bg-white px-2.5 py-1 font-medium focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-navy-700/40 disabled:opacity-40"
              >
                Prev
              </button>
              <button
                type="button"
                onClick={() => setPage((p) => Math.min(p + 1, totalPages))}
                disabled={page >= totalPages}
                className="rounded border border-slate-300 bg-white px-2.5 py-1 font-medium focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-navy-700/40 disabled:opacity-40"
              >
                Next
              </button>
            </div>
          </div>
        </div>
      </div>

      {user && (
        <BreakDiffDrawer
          brk={selected}
          user={user}
          onClose={() => setSelected(null)}
          onUpdated={(msg) => {
            if (msg) setNotice({ kind: "success", text: msg });
            load();
          }}
        />
      )}
    </AppShell>
  );
}
