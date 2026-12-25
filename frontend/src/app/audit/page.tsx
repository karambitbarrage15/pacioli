"use client";

import React, { useCallback, useEffect, useState } from "react";
import { Shield } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { useAuth } from "@/lib/auth";
import { apiFetch, AuditEventItem } from "@/lib/api";

function safePrettyJson(raw: string): string {
  try {
    return JSON.stringify(JSON.parse(raw), null, 2);
  } catch {
    return raw;
  }
}

export default function AuditPage() {
  const { user } = useAuth();
  const [events, setEvents] = useState<AuditEventItem[]>([]);
  const [filter, setFilter] = useState("");
  const [expanded, setExpanded] = useState<number | null>(null);
  const [loading, setLoading] = useState(false);
  const [err, setErr] = useState("");

  const load = useCallback(() => {
    if (!user) return;
    setLoading(true);
    setErr("");
    const qs = filter ? `?event_type=${filter}&limit=200` : "?limit=200";
    apiFetch<AuditEventItem[]>(`/audit${qs}`)
      .then(setEvents)
      .catch((e) => setErr(e instanceof Error ? e.message : "Failed to load audit trail"))
      .finally(() => setLoading(false));
  }, [user, filter]);

  useEffect(() => {
    load();
  }, [load]);

  return (
    <AppShell
      title="Immutable Audit Trail"
      subtitle="Append-only event log protected by database-level UPDATE/DELETE triggers"
    >
      <div className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white p-3.5 shadow-sm">
          <div className="flex items-center gap-2 text-xs font-medium text-teal-800">
            <Shield className="h-4 w-4 text-teal-600" aria-hidden="true" />
            <span>
              <strong>{events.length}</strong> tamper-evident event(s) loaded
            </span>
          </div>
          <select
            value={filter}
            onChange={(e) => setFilter(e.target.value)}
            aria-label="Filter audit events by type"
            className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-navy-700/40"
          >
            <option value="">All Event Types</option>
            <option value="INGEST_COMPLETED">Ingest Completed</option>
            <option value="RECON_COMPLETED">Recon Completed</option>
            <option value="RESOLUTION_PROPOSED">Resolution Proposed</option>
            <option value="RESOLUTION_APPROVED">Resolution Approved</option>
            <option value="RESOLUTION_REJECTED">Resolution Rejected</option>
            <option value="REPORT_EXPORTED_EXCEL">Excel Export</option>
            <option value="REPORT_EXPORTED_PDF">PDF Export</option>
            <option value="USER_LOGIN">User Login</option>
          </select>
        </div>

        {err && (
          <div
            role="alert"
            className="flex items-center justify-between gap-3 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-xs text-rose-800"
          >
            <span>{err}</span>
            <button type="button" onClick={load} className="font-semibold underline">
              Retry
            </button>
          </div>
        )}

        <div className="divide-y divide-slate-200 overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">
          {loading && events.length === 0 && (
            <div className="p-6 text-center text-xs text-slate-500">
              Loading immutable audit log...
            </div>
          )}
          {!loading && !err && events.length === 0 && (
            <div className="p-6 text-center text-xs text-slate-500">
              No audit events match this filter.
            </div>
          )}
          {events.map((ev) => {
            const isOpen = expanded === ev.id;
            return (
              <div key={ev.id} className="p-4 transition hover:bg-slate-50/70">
                <button
                  type="button"
                  aria-expanded={isOpen}
                  onClick={() => setExpanded(isOpen ? null : ev.id)}
                  className="flex w-full flex-wrap items-center justify-between gap-2 rounded text-left focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-navy-700/40"
                >
                  <div className="flex flex-wrap items-center gap-2.5">
                    <span className="font-mono text-[11px] font-bold text-slate-500">
                      #{ev.id}
                    </span>
                    <span className="rounded bg-navy-900 px-2 py-0.5 font-mono text-[10px] font-semibold text-white">
                      {ev.event_type}
                    </span>
                    <span className="text-xs font-medium text-navy-950">
                      {ev.summary}
                    </span>
                  </div>
                  <div className="flex items-center gap-3 text-[11px] text-slate-500">
                    <span>
                      {ev.actor_email} ({ev.actor_role})
                    </span>
                    <span className="font-mono">
                      {ev.created_at.slice(0, 19).replace("T", " ")} UTC
                    </span>
                  </div>
                </button>
                {isOpen && ev.payload_json && (
                  <pre className="mt-3 overflow-x-auto rounded-lg border border-slate-200 bg-slate-900 p-3 font-mono text-[11px] text-teal-200">
                    {safePrettyJson(ev.payload_json)}
                  </pre>
                )}
              </div>
            );
          })}
        </div>
      </div>
    </AppShell>
  );
}
