"use client";

import React, { useState } from "react";
import { Download, FileText } from "lucide-react";
import { downloadReport } from "@/lib/api";

export function ExportButtons({ fundCode }: { fundCode: string }) {
  const [busy, setBusy] = useState<"excel" | "pdf" | null>(null);
  const [err, setErr] = useState("");

  const handle = async (kind: "excel" | "pdf") => {
    setBusy(kind);
    setErr("");
    try {
      await downloadReport(fundCode, kind);
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Export failed");
    } finally {
      setBusy(null);
    }
  };

  return (
    <div className="relative flex items-center gap-1.5">
      <button
        type="button"
        onClick={() => handle("excel")}
        disabled={busy !== null}
        className="flex items-center gap-1.5 rounded-lg border border-emerald-200 bg-emerald-50 px-2.5 py-1.5 text-xs font-semibold text-emerald-800 transition hover:bg-emerald-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-emerald-600/50 disabled:opacity-50"
      >
        <Download className="h-3.5 w-3.5" aria-hidden="true" />
        {busy === "excel" ? "Exporting..." : "Excel"}
      </button>
      <button
        type="button"
        onClick={() => handle("pdf")}
        disabled={busy !== null}
        className="flex items-center gap-1.5 rounded-lg border border-navy-700/20 bg-navy-900 px-2.5 py-1.5 text-xs font-semibold text-white transition hover:bg-navy-800 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-navy-700/60 disabled:opacity-50"
      >
        <FileText className="h-3.5 w-3.5" aria-hidden="true" />
        {busy === "pdf" ? "Building..." : "PDF"}
      </button>
      {err && (
        <div
          role="alert"
          className="absolute right-0 top-10 z-40 flex items-center gap-2 whitespace-nowrap rounded-lg border border-rose-200 bg-rose-50 px-3 py-1.5 text-[11px] font-medium text-rose-800 shadow-md"
        >
          <span>{err}</span>
          <button
            type="button"
            onClick={() => setErr("")}
            aria-label="Dismiss export error"
            className="font-bold text-rose-700 hover:text-rose-900"
          >
            ×
          </button>
        </div>
      )}
    </div>
  );
}
