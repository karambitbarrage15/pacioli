"use client";

import React, { useState } from "react";
import { MessageSquareText, Send, ShieldCheck, X } from "lucide-react";
import { apiFetch } from "@/lib/api";

interface CopilotResponse {
  answer: string;
  mode: string;
  citations: Array<{ ref: string; heading: string; body: string }>;
  tool_calls: Array<{ tool: string }>;
}

const SAMPLE_PROMPTS = [
  "Why did the fund breach concentration limits?",
  "Summarize open price breaks > $500",
  "What is the current 95% VaR and Sharpe ratio?",
];

export function CopilotDrawer({
  open,
  onClose,
  fundCode,
}: {
  open: boolean;
  onClose: () => void;
  fundCode: string;
}) {
  const [question, setQuestion] = useState("");
  const [busy, setBusy] = useState(false);
  const [history, setHistory] = useState<
    Array<{ q: string; res: CopilotResponse }>
  >([]);

  if (!open) return null;

  const ask = async (text: string) => {
    const q = text.trim();
    if (!q || busy) return;
    setBusy(true);
    try {
      const res = await apiFetch<CopilotResponse>("/copilot/query", {
        method: "POST",
        body: JSON.stringify({ fund_code: fundCode, question: q }),
      });
      setHistory((h) => [...h, { q, res }]);
      setQuestion("");
    } catch (err) {
      alert(err instanceof Error ? err.message : "Copilot query failed");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex justify-end bg-slate-900/40 backdrop-blur-[2px]">
      <div className="flex h-full w-full max-w-md flex-col bg-white shadow-2xl">
        <div className="flex items-center justify-between border-b border-slate-200 bg-navy-950 px-5 py-4 text-white">
          <div className="flex items-center gap-2.5">
            <MessageSquareText className="h-5 w-5 text-teal-400" />
            <div>
              <div className="text-sm font-semibold">Grounded Policy Copilot</div>
              <div className="text-[11px] text-slate-400">
                Fund {fundCode} · Zero-hallucination SQL/IPS tools
              </div>
            </div>
          </div>
          <button onClick={onClose} className="rounded p-1 hover:bg-white/10">
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="flex-1 space-y-4 overflow-y-auto p-4">
          {history.length === 0 && (
            <div className="space-y-3 rounded-xl border border-slate-200 bg-slate-50 p-4">
              <div className="flex items-center gap-2 text-xs font-semibold text-navy-900">
                <ShieldCheck className="h-4 w-4 text-teal-600" />
                Every figure comes from live DB &amp; risk tools
              </div>
              <p className="text-xs text-slate-600">
                Ask about active compliance breaches, reconciliation exceptions,
                or portfolio VaR/Sharpe metrics. IPS-2026 policy clauses are
                cited automatically.
              </p>
              <div className="space-y-1.5">
                {SAMPLE_PROMPTS.map((p) => (
                  <button
                    key={p}
                    onClick={() => ask(p)}
                    className="block w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-left text-xs font-medium text-navy-800 transition hover:border-teal-400 hover:bg-teal-50/40"
                  >
                    {p}
                  </button>
                ))}
              </div>
            </div>
          )}

          {history.map((item, idx) => (
            <div key={idx} className="space-y-2">
              <div className="ml-8 rounded-lg bg-navy-900 px-3 py-2 text-xs text-white">
                {item.q}
              </div>
              <div className="mr-4 rounded-xl border border-slate-200 bg-slate-50 p-3 text-xs leading-relaxed text-slate-800">
                <pre className="whitespace-pre-wrap font-sans">{item.res.answer}</pre>
                {item.res.tool_calls.length > 0 && (
                  <div className="mt-2.5 flex flex-wrap gap-1 border-t border-slate-200 pt-2">
                    {item.res.tool_calls.map((t, i) => (
                      <span
                        key={i}
                        className="rounded bg-teal-100 px-1.5 py-0.5 font-mono text-[10px] font-medium text-teal-800"
                      >
                        tool:{t.tool}
                      </span>
                    ))}
                  </div>
                )}
              </div>
            </div>
          ))}
        </div>

        <form
          onSubmit={(e) => {
            e.preventDefault();
            ask(question);
          }}
          className="flex items-center gap-2 border-t border-slate-200 p-3"
        >
          <input
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            placeholder="Ask about breaches, breaks, or VaR..."
            className="flex-1 rounded-lg border border-slate-300 px-3 py-2 text-xs outline-none focus:border-navy-700"
          />
          <button
            type="submit"
            disabled={busy || !question.trim()}
            className="flex items-center gap-1 rounded-lg bg-navy-900 px-3 py-2 text-xs font-semibold text-white hover:bg-navy-800 disabled:opacity-50"
          >
            <Send className="h-3.5 w-3.5" />
          </button>
        </form>
      </div>
    </div>
  );
}
