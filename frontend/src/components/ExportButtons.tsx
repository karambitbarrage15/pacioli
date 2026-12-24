"use client";

import React, { useState } from "react";
import { Download, FileText } from "lucide-react";
import { downloadReport } from "@/lib/api";

export function ExportButtons({ fundCode }: { fundCode: string }) {
  const [busy, setBusy] = useState<"excel" | "pdf" | null>(null);

  const handle = async (kind: "excel" | "pdf") => {
    setBusy(kind);
    try {
      await downloadReport(fundCode, kind);
    } catch (err) {
      alert(err instanceof Error ? err.message : "Export failed");
    } finally {
      setBusy(null);
    }
  };

  return (
    <div className="flex items-center gap-1.5">
      <button
        onClick={() => handle("excel")}
        disabled={busy !== null}
        className="flex items-center gap-1.5 rounded-lg border border-emerald-200 bg-emerald-50 px-2.5 py-1.5 text-xs font-semibold text-emerald-800 transition hover:bg-emerald-100 disabled:opacity-50"
      >
        <Download className="h-3.5 w-3.5" />
        {busy === "excel" ? "Exporting..." : "Excel"}
      </button>
      <button
        onClick={() => handle("pdf")}
        disabled={busy !== null}
        className="flex items-center gap-1.5 rounded-lg border border-navy-700/20 bg-navy-900 px-2.5 py-1.5 text-xs font-semibold text-white transition hover:bg-navy-800 disabled:opacity-50"
      >
        <FileText className="h-3.5 w-3.5" />
        {busy === "pdf" ? "Building..." : "PDF"}
      </button>
    </div>
  );
}
