"use client";

import React, { useEffect, useState } from "react";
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
  onUpdated: (message?: string) => void;
}) {
  const [action, setAction] = useState("ACCEPT_CUSTODIAN");
  const [rationale, setRationale] = useState("");
  const [comment, setComment] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");

  useEffect(() => {
    if (!brk) return;
    setErr("");
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [brk, onClose]);

  if (!brk) return null;

  const canPropose =
    brk.status === "OPEN" && (user.role === "ANALYST" || user.role === "MANAGER");
  const canDecide =
    brk.status === "PENDING_APPROVAL" &&
    brk.pending_resolution_id !== null &&
    user.role === "MANAGER";
  const isSelfMaker = brk.pending_maker_id === user.id;
  const trimmedRationale = rationale.trim();

  const submitProposal = async () => {
    setBusy(true);
    setErr("");
    try {
      await apiFetch(`/recon/breaks/${brk.id}/propose`, {
        method: "POST",
        body: JSON.stringify({ action, rationale: trimmedRationale }),
      });
      setRationale("");
      onUpdated(`Proposal submitted for break #${brk.id} — awaiting MANAGER approval.`);
      onClose();
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Failed to propose resolution");
    } finally {
      setBusy(false);
    }
  };

  const decide = async (kind: "approve" | "reject") => {
    if (!brk.pending_resolution_id || isSelfMaker) return;
    setBusy(true);
    setErr("");
    try {
      await apiFetch(`/recon/resolutions/${brk.pending_resolution_id}/${kind}`, {
        method: "POST",
        body: JSON.stringify({ comment }),
      });
      setComment("");
      onUpdated(
        kind === "approve"
          ? `Approved break #${brk.id} — balanced adjustment posted to immutable ledger.`
          : `Rejected proposal for break #${brk.id} — break reopened.`
      );
      onClose();
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Decision failed");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div
      className="fixed inset-0 z-50 flex justify-end bg-slate-900/45 backdrop-blur-[2px]"
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-label={`Break #${brk.id} reconciliation diff`}
        className="flex h-full w-full max-w-lg flex-col bg-white shadow-2xl"
      >
        <div className="flex items-center justify-between border-b border-slate-200 px-5 py-4">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <span className="font-mono text-sm font-bold text-navy-900">
                Break #{brk.id}
              </span>
              <span className="rounded bg-slate-100 px-2 py-0.5 text-[10px] font-semibold text-slate-700">
                {brk.break_type.replaceAll("_", " ")}
              </span>
              <span className="rounded bg-amber-100 px-2 py-0.5 text-[10px] font-semibold text-amber-800">
                {brk.status.replaceAll("_", " ")}
              </span>
            </div>
            <div className="mt-0.5 font-mono text-[11px] text-slate-500">
              {brk.external_trade_id}
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close break diff drawer"
            className="rounded p-1.5 text-slate-500 transition hover:bg-slate-100 hover:text-slate-900 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-navy-700/60"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="flex-1 space-y-5 overflow-y-auto p-5">
          <p className="rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs leading-relaxed text-slate-700">
            {brk.detail}
          </p>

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
                    <td className="px-3 py-2 font-medium text-slate-600">Price (4 dp)</td>
                    <td className="px-3 py-2 text-right font-mono">{fmtPrice(brk.internal_price, 4)}</td>
                    <td className="px-3 py-2 text-right font-mono">{fmtPrice(brk.custodian_price, 4)}</td>
                  </tr>
                  <tr>
                    <td className="px-3 py-2 font-medium text-slate-600">Settle Date</td>
                    <td className="px-3 py-2 text-right font-mono">{brk.internal_settle_date || "—"}</td>
                    <td className="px-3 py-2 text-right font-mono">{brk.custodian_settle_date || "—"}</td>
                  </tr>
                  <tr className="bg-rose-50/50">
                    <td className="px-3 py-2 font-semibold text-rose-800">Notional Diff</td>
                    <td colSpan={2} className="px-3 py-2 text-right font-mono font-bold text-rose-700">
                      {fmtUsd(brk.notional_diff, true)}
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>
          </div>

          {err && (
            <div role="alert" className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">
              {err}
            </div>
          )}

          {canPropose && (
            <div className="space-y-3 rounded-xl border border-sky-200 bg-sky-50/40 p-4">
              <div className="text-xs font-semibold text-navy-900">
                Propose Resolution (Maker Step)
              </div>
              <select
                value={action}
                onChange={(e) => setAction(e.target.value)}
                aria-label="Resolution action"
                className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-navy-700/50"
              >
                <option value="ACCEPT_CUSTODIAN">Accept Custodian (Post Balanced Adjustment)</option>
                <option value="ADJUST_LEDGER">Adjust Ledger (Post Balanced Adjustment)</option>
                <option value="DISMISS_DUPLICATE">Dismiss Duplicate Feed Row</option>
                <option value="WAIVE">Waive Break (Documented Exception)</option>
              </select>
              <div>
                <textarea
                  value={rationale}
                  onChange={(e) => setRationale(e.target.value)}
                  rows={3}
                  aria-label="Resolution rationale"
                  placeholder="Provide documented rationale..."
                  className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs focus-visible:border-navy-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-navy-700/40"
                />
                <div className={`mt-1 text-right text-[10.5px] ${trimmedRationale.length >= 5 ? "text-emerald-700" : "text-slate-500"}`}>
                  {trimmedRationale.length} / 5 min characters
                </div>
              </div>
              <button
                type="button"
                onClick={submitProposal}
                disabled={busy || trimmedRationale.length < 5}
                className="w-full rounded-lg bg-navy-900 px-3 py-2 text-xs font-semibold text-white transition hover:bg-navy-800 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-navy-700/60 disabled:opacity-50"
              >
                {busy ? "Submitting..." : "Submit for Checker Approval"}
              </button>
            </div>
          )}

          {brk.status === "PENDING_APPROVAL" && (
            <div className="space-y-3 rounded-xl border border-teal-200 bg-teal-50/50 p-4">
              <div className="text-xs font-semibold text-navy-900">
                Pending Checker Review · {brk.pending_action?.replaceAll("_", " ")}
              </div>
              {canDecide ? (
                <>
                  {isSelfMaker && (
                    <div className="rounded-lg border border-amber-300 bg-amber-50 p-2.5 text-[11px] font-medium text-amber-900">
                      Segregation of duties: you proposed this resolution, so approval is disabled. Sign in as a different MANAGER to review.
                    </div>
                  )}
                  <textarea
                    value={comment}
                    onChange={(e) => setComment(e.target.value)}
                    rows={2}
                    aria-label="Checker review comment"
                    placeholder="Optional checker review comment..."
                    className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-600/40"
                  />
                  <div className="flex gap-2">
                    <button
                      type="button"
                      onClick={() => decide("approve")}
                      disabled={busy || isSelfMaker}
                      className="flex flex-1 items-center justify-center gap-1.5 rounded-lg bg-teal-600 px-3 py-2 text-xs font-semibold text-white transition hover:bg-teal-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-600/50 disabled:cursor-not-allowed disabled:opacity-50"
                    >
                      <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
                      Approve &amp; Post Adjustment
                    </button>
                    <button
                      type="button"
                      onClick={() => decide("reject")}
                      disabled={busy || isSelfMaker}
                      className="flex items-center justify-center gap-1.5 rounded-lg border border-rose-300 bg-white px-3 py-2 text-xs font-semibold text-rose-700 transition hover:bg-rose-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-rose-500/40 disabled:cursor-not-allowed disabled:opacity-50"
                    >
                      <XCircle className="h-3.5 w-3.5" aria-hidden="true" />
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
            <div className="rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900">
              Read-only <strong>AUDITOR</strong> access. Mutations are disabled.
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
