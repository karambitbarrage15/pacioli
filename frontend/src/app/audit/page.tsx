"use client";

import React, { useEffect, useState } from "react";
import { Shield } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { useAuth } from "@/lib/auth";
import { apiFetch, AuditEventItem } from "@/lib/api";

export default function AuditPage() {
  const { user } = useAuth();
  const [events, setEvents] = useState<AuditEventItem[]>([]);
  const [filter, setFilter] = useState("");
  const [expanded, setExpanded] = useState<number | null>(null);

  useEffect(() => {
    if (!user) return;
    const qs = filter ? `?event_type=${filter}&limit=200` : "?limit=200";
    apiFetch<AuditEventItem[]>(`/audit${qs}`)
      .then(setEvents)
      .catch(() => {});
  }, [user, filter]);

  return (
    <AppShell
      title="Immutable Audit Trail"
      subtitle="Append-only event log protected by database-level UPDATE/DELETE triggers"
    >
      <div className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white p-3.5 shadow-sm">
          <div className="flex items-center gap-2 text-xs font-medium text-teal-800">
            <Shield className="h-4 w-4 text-teal-600" />
            <span>
              <strong>{events.length}</strong> tamper-evident event(s) loaded
            </span>
          </div>
          <select
            value={filter}
            onChange={(e) => setFilter(e.target.value)}
            className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs"
          >
            <option value="">All Event Types</option>
            <option value="INGEST_COMPLETED">INGEST_COMPLETED</option>
            <option value="RECON_COMPLETED">RECON_COMPLETED</option>
            <option value="RESOLUTION_PROPOSED">RESOLUTION_PROPOSED</option>
            <option value="RESOLUTION_APPROVED">RESOLUTION_APPROVED</option>
            <option value="RESOLUTION_REJECTED">RESOLUTION_REJECTED</option>
            <option value="REPORT_EXPORTED_EXCEL">REPORT_EXPORTED_EXCEL</option>
            <option value="REPORT_EXPORTED_PDF">REPORT_EXPORTED_PDF</option>
            <option value="USER_LOGIN">USER_LOGIN</option>
          </select>
        </div>

        <div className="divide-y divide-slate-200 overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">
          {events.map((ev) => (
            <div key={ev.id} className="p-4 transition hover:bg-slate-50/70">
              <div
                onClick={() => setExpanded(expanded === ev.id ? null : ev.id)}
                className="flex cursor-pointer flex-wrap items-center justify-between gap-2"
              >
                <div className="flex items-center gap-2.5">
                  <span className="font-mono text-[11px] font-bold text-slate-400">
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
              </div>
              {expanded === ev.id && ev.payload_json && (
                <pre className="mt-3 overflow-x-auto rounded-lg border border-slate-200 bg-slate-900 p-3 font-mono text-[11px] text-teal-200">
                  {JSON.stringify(JSON.parse(ev.payload_json), null, 2)}
                </pre>
              )}
            </div>
          ))}
        </div>
      </div>
    </AppShell>
  );
}
