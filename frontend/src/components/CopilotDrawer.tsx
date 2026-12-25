"use client";

import React, { useEffect, useRef, useState } from "react";
import { BookOpen, MessageSquareText, Send, ShieldCheck, X } from "lucide-react";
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
  const [error, setError] = useState("");
  const [history, setHistory] = useState<
    Array<{ q: string; res: CopilotResponse }>
  >([]);
  const endRef = useRef<HTMLDivElement | null>(null);
  const inputRef = useRef<HTMLInputElement | null>(null);

  useEffect(() => {
    if (!open) return;
    inputRef.current?.focus();
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onClose]);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [history, busy]);

  if (!open) return null;

  const ask = async (text: string) => {
    const q = text.trim();
    if (!q || busy) return;
    setBusy(true);
    setError("");
    try {
      const res = await apiFetch<CopilotResponse>("/copilot/query", {
        method: "POST",
        body: JSON.stringify({ fund_code: fundCode, question: q }),
      });
      setHistory((h) => [...h, { q, res }]);
      setQuestion("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Copilot query failed");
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
        aria-label="Grounded Policy Copilot"
        className="flex h-full w-full max-w-md flex-col bg-white shadow-2xl"
      >
        <div className="flex items-center justify-between border-b border-slate-200 bg-navy-950 px-5 py-4 text-white">
          <div className="flex items-center gap-2.5">
            <MessageSquareText className="h-5 w-5 text-teal-400" aria-hidden="true" />
            <div>
              <div className="text-sm font-semibold">Grounded Policy Copilot</div>
              <div className="text-[11px] text-slate-300">
                Fund {fundCode} · SQL &amp; IPS-2026 tools
              </div>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close policy copilot"
            className="rounded p-1.5 text-slate-300 transition hover:bg-white/10 hover:text-white focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-400"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="flex-1 space-y-4 overflow-y-auto p-4">
          {history.length === 0 && !busy && (
            <div className="space-y-3 rounded-xl border border-slate-200 bg-slate-50 p-4">
              <div className="flex items-center gap-2 text-xs font-semibold text-navy-900">
                <ShieldCheck className="h-4 w-4 text-teal-600" aria-hidden="true" />
                Every figure comes from live DB &amp; risk tools
              </div>
              <p className="text-xs leading-relaxed text-slate-600">
                Ask about active compliance breaches, reconciliation exceptions,
                or portfolio VaR/Sharpe metrics. IPS-2026 policy clauses are
                cited below each answer.
              </p>
              <div className="space-y-1.5">
                {SAMPLE_PROMPTS.map((p) => (
                  <button
                    key={p}
                    type="button"
                    onClick={() => ask(p)}
                    className="block w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-left text-xs font-medium text-navy-800 transition hover:border-teal-400 hover:bg-teal-50/40 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-500"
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
              <div className="mr-4 space-y-2.5 rounded-xl border border-slate-200 bg-slate-50 p-3 text-xs leading-relaxed text-slate-800">
                <pre className="whitespace-pre-wrap font-sans">{item.res.answer}</pre>

                {item.res.citations && item.res.citations.length > 0 && (
                  <div className="space-y-1.5 border-t border-slate-200 pt-2">
                    <div className="flex items-center gap-1.5 text-[10.5px] font-semibold uppercase tracking-wide text-slate-600">
                      <BookOpen className="h-3 w-3 text-teal-700" aria-hidden="true" />
                      Cited Policy Clauses
                    </div>
                    {item.res.citations.map((c) => (
                      <div
                        key={c.ref}
                        className="rounded-md border border-slate-200 bg-white px-2.5 py-2 text-[11px]"
                      >
                        <div className="font-mono font-semibold text-navy-900">
                          {c.ref} — {c.heading}
                        </div>
                        <p className="mt-0.5 text-slate-600">{c.body}</p>
                      </div>
                    ))}
                  </div>
                )}

                {item.res.tool_calls.length > 0 && (
                  <div className="flex flex-wrap gap-1 border-t border-slate-200 pt-2">
                    {item.res.tool_calls.map((t, i) => (
                      <span
                        key={i}
                        className="rounded bg-teal-100 px-1.5 py-0.5 font-mono text-[10px] font-medium text-teal-900"
                      >
                        tool:{t.tool}
                      </span>
                    ))}
                  </div>
                )}
              </div>
            </div>
          ))}

          {busy && (
            <div className="mr-12 flex items-center gap-2 rounded-xl border border-slate-200 bg-slate-50 px-3 py-2.5 text-xs text-slate-600">
              <div className="h-3.5 w-3.5 animate-spin rounded-full border-2 border-navy-900 border-t-transparent" />
              Querying live fund ledger &amp; IPS-2026 rules...
            </div>
          )}

          {error && (
            <div
              role="alert"
              className="flex items-center justify-between gap-2 rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-800"
            >
              <span>{error}</span>
              <button
                type="button"
                onClick={() => setError("")}
                className="font-semibold underline"
              >
                Dismiss
              </button>
            </div>
          )}
          <div ref={endRef} />
        </div>

        <form
          onSubmit={(e) => {
            e.preventDefault();
            ask(question);
          }}
          className="flex items-center gap-2 border-t border-slate-200 p-3"
        >
          <input
            ref={inputRef}
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            aria-label="Ask policy copilot"
            placeholder="Ask about breaches, breaks, or VaR..."
            className="flex-1 rounded-lg border border-slate-300 px-3 py-2 text-xs focus-visible:border-navy-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-navy-700/30"
          />
          <button
            type="submit"
            disabled={busy || !question.trim()}
            aria-label="Send question"
            className="flex items-center gap-1 rounded-lg bg-navy-900 px-3 py-2 text-xs font-semibold text-white transition hover:bg-navy-800 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-navy-700/60 disabled:opacity-50"
          >
            <Send className="h-3.5 w-3.5" aria-hidden="true" />
          </button>
        </form>
      </div>
    </div>
  );
}
