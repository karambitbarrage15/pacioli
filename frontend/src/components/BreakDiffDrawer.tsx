"use client";

import React, { useState } from "react";
import { CheckCircle2, X, XCircle } from "lucide-react";
import { apiFetch, fmtPrice, fmtUsd, ReconBreakItem, User } from "@/lib/api";

export function BreakDiffDrawer({
  brk,
  user,
  onClose,
  onUpdated,
}: {
  brk: ReconBreakItem | null;
  user: User;
  onClose: () => void;
  onUpdated: () => void;
}) {
  const [action, setAction] = useState("ACCEPT_CUSTODIAN");
  const [rationale, setRationale] = useState("");
  const [comment, setComment] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");

  if (!brk) return null;

  const canPropose =
    brk.status === "OPEN" && (user.role === "ANALYST" || user.role === "MANAGER");
  const canDecide =
    brk.status === "PENDING_APPROVAL" &&
    brk.pending_resolution_id !== null &&
    user.role === "MANAGER";
  const isSelfMaker = brk.pending_maker_id === user.id;

  const submitProposal = async () => {
    setBusy(true);
    setErr("");
    try {
      await apiFetch(`/recon/breaks/${brk.id}/propose`, {
        method: "POST",
        body: JSON.stringify({ action, rationale }),
      });
      setRationale("");
      onUpdated();
      onClose();
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Failed to propose resolution");
    } finally {
      setBusy(false);
    }
  };

  const decide = async (kind: "approve" | "reject") => {
    if (!brk.pending_resolution_id) return;
    setBusy(true);
    setErr("");
    try {
      await apiFetch(`/recon/resolutions/${brk.pending_resolution_id}/${kind}`, {
        method: "POST",
        body: JSON.stringify({ comment }),
      });
      setComment("");
      onUpdated();
      onClose();
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Decision failed");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex justify-end bg-slate-900/40 backdrop-blur-[2px]">
      <div className="flex h-full w-full max-w-lg flex-col bg-white shadow-2xl">
        <div className="flex items-center justify-between border-b border-slate-200 px-5 py-4">
          <div>
            <div className="flex items-center gap-2">
              <span className="font-mono text-sm font-bold text-navy-900">
                Break #{brk.id}
              </span>
              <span className="rounded bg-slate-100 px-2 py-0.5 text-[10px] font-semibold text-slate-700">
                {brk.break_type}
              </span>
              <span className="rounded bg-amber-100 px-2 py-0.5 text-[10px] font-semibold text-amber-800">
                {brk.status}
              </span>
            </div>
            <div className="mt-0.5 font-mono text-[11px] text-slate-500">
              {brk.external_trade_id}
            </div>
          </div>
          <button onClick={onClose} className="rounded p-1 hover:bg-slate-100">
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="flex-1 space-y-5 overflow-y-auto p-5">
          <p className="rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs text-slate-700">
            {brk.detail}
          </p>

          {/* Side-by-side Ledger vs Custodian Diff */}
          <div>
            <h3 className="mb-2 text-xs font-semibold uppercase tracking-wider text-slate-500">
              Side-by-Side Reconciliation Diff
            </h3>
            <div className="overflow-hidden rounded-xl border border-slate-200">
              <table className="w-full text-xs">
                <thead className="bg-slate-50 text-slate-600">
                  <tr>
                    <th className="px-3 py-2 text-left font-semibold">Field</th>
                    <th className="px-3 py-2 text-right font-semibold">Internal Ledger</th>
                    <th className="px-3 py-2 text-right font-semibold">Custodian</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 tabular-nums">
                  <tr>
                    <td className="px-3 py-2 font-medium text-slate-600">Quantity</td>
                    <td className="px-3 py-2 text-right font-mono">{brk.internal_qty ? Number(brk.internal_qty).toFixed(2) : "—"}</td>
                    <td className="px-3 py-2 text-right font-mono">{brk.custodian_qty ? Number(brk.custodian_qty).toFixed(2) : "—"}</td>
                  </tr>
                  <tr>
                    <td className="px-3 py-2 font-medium text-slate-600">Price</td>
                    <td className="px-3 py-2 text-right font-mono">{fmtPrice(brk.internal_price)}</td>
                    <td className="px-3 py-2 text-right font-mono">{fmtPrice(brk.custodian_price)}</td>
                  </tr>
                  <tr>
                    <td className="px-3 py-2 font-medium text-slate-600">Settle Date</td>
                    <td className="px-3 py-2 text-right font-mono">{brk.internal_settle_date || "—"}</td>
                    <td className="px-3 py-2 text-right font-mono">{brk.custodian_settle_date || "—"}</td>
                  </tr>
                  <tr className="bg-rose-50/50">
                    <td className="px-3 py-2 font-semibold text-rose-800">Notional Diff</td>
                    <td colSpan={2} className="px-3 py-2 text-right font-mono font-bold text-rose-700">
                      {fmtUsd(brk.notional_diff)}
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>
          </div>

          {err && (
            <div className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">
              {err}
            </div>
          )}

          {/* Maker Step */}
          {canPropose && (
            <div className="space-y-3 rounded-xl border border-sky-200 bg-sky-50/40 p-4">
              <div className="text-xs font-semibold text-navy-900">
                Propose Resolution (Maker Step)
              </div>
              <select
                value={action}
                onChange={(e) => setAction(e.target.value)}
                className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs"
              >
                <option value="ACCEPT_CUSTODIAN">Accept Custodian (Post Balanced Adjustment)</option>
                <option value="ADJUST_LEDGER">Adjust Ledger (Post Balanced Adjustment)</option>
                <option value="DISMISS_DUPLICATE">Dismiss Duplicate Feed Row</option>
                <option value="WAIVE">Waive Break (Documented Exception)</option>
              </select>
              <textarea
                value={rationale}
                onChange={(e) => setRationale(e.target.value)}
                rows={3}
                placeholder="Provide documented rationale (min 5 chars)..."
                className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs outline-none focus:border-navy-700"
              />
              <button
                onClick={submitProposal}
                disabled={busy || rationale.trim().length < 5}
                className="w-full rounded-lg bg-navy-900 px-3 py-2 text-xs font-semibold text-white transition hover:bg-navy-800 disabled:opacity-50"
              >
                {busy ? "Submitting..." : "Submit for Checker Approval"}
              </button>
            </div>
          )}

          {/* Checker Step */}
          {brk.status === "PENDING_APPROVAL" && (
            <div className="space-y-3 rounded-xl border border-teal-200 bg-teal-50/50 p-4">
              <div className="text-xs font-semibold text-navy-900">
                Pending Checker Review · Action: {brk.pending_action}
              </div>
              {canDecide ? (
                <>
                  {isSelfMaker && (
                    <div className="rounded-lg border border-amber-300 bg-amber-50 p-2.5 text-[11px] font-medium text-amber-800">
                      Segregation of duties active: you proposed this resolution, so the backend will reject self-approval (403). Sign in as another manager to approve.
                    </div>
                  )}
                  <textarea
                    value={comment}
                    onChange={(e) => setComment(e.target.value)}
                    rows={2}
                    placeholder="Optional checker review comment..."
                    className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs outline-none"
                  />
                  <div className="flex gap-2">
                    <button
                      onClick={() => decide("approve")}
                      disabled={busy}
                      className="flex flex-1 items-center justify-center gap-1.5 rounded-lg bg-teal-600 px-3 py-2 text-xs font-semibold text-white hover:bg-teal-700 disabled:opacity-50"
                    >
                      <CheckCircle2 className="h-3.5 w-3.5" />
                      Approve &amp; Post Adjustment
                    </button>
                    <button
                      onClick={() => decide("reject")}
                      disabled={busy}
                      className="flex items-center justify-center gap-1.5 rounded-lg border border-rose-300 bg-white px-3 py-2 text-xs font-semibold text-rose-700 hover:bg-rose-50 disabled:opacity-50"
                    >
                      <XCircle className="h-3.5 w-3.5" />
                      Reject
                    </button>
                  </div>
                </>
              ) : (
                <p className="text-xs text-slate-600">
                  Awaiting a <strong>MANAGER</strong> checker to approve or reject this proposal.
                </p>
              )}
            </div>
          )}

          {user.role === "AUDITOR" && (
            <div className="rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs text-amber-800">
              Read-only <strong>AUDITOR</strong> access. Mutations are disabled.
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
