"use client";

import React, { useState } from "react";
import Link from "next/link";
import {
  ArrowRight,
  ArrowUpRight,
  Check,
  GitBranch,
  Lock,
  ShieldCheck,
  Terminal,
} from "lucide-react";

type TabKey = "recon" | "risk" | "audit";

interface DemoBreak {
  id: string;
  symbol: string;
  type: string;
  severity: "CRITICAL" | "HIGH" | "MEDIUM";
  internalPx: string;
  custodianPx: string;
  delta: string;
  status: string;
  note: string;
}

const DEMO_BREAKS: DemoBreak[] = [
  {
    id: "BRK-4092",
    symbol: "NVDA",
    type: "PRICE_BREAK",
    severity: "CRITICAL",
    internalPx: "$138.4200",
    custodianPx: "$139.1800",
    delta: "-$11,400",
    status: "PENDING_APPROVAL",
    note: "54.9 bps execution drift outside 1.0 bps IPS-2026-SEC-4 tolerance.",
  },
  {
    id: "BRK-4089",
    symbol: "MSFT",
    type: "QTY_BREAK",
    severity: "HIGH",
    internalPx: "420.00 sh",
    custodianPx: "445.00 sh",
    delta: "+$10,275",
    status: "OPEN",
    note: "Partial fill reported on custodian statement; awaiting broker confirm.",
  },
  {
    id: "BRK-4081",
    symbol: "BLK",
    type: "DUPLICATE",
    severity: "HIGH",
    internalPx: "1 entry",
    custodianPx: "2 entries",
    delta: "$16,412",
    status: "OPEN",
    note: "Duplicate custodian reference CUST-FT-USCORE-42-DUP flagged in Pass 1.",
  },
  {
    id: "BRK-4074",
    symbol: "JPM",
    type: "SETTLEMENT_DELAY",
    severity: "MEDIUM",
    internalPx: "2026-12-22",
    custodianPx: "2026-12-23",
    delta: "$0.00",
    status: "RESOLVED",
    note: "T+1 settlement drift resolved by MANAGER approval (ADJ-9F2A1C).",
  },
];

const AUDIT_FEED = [
  {
    ts: "14:02:11.482",
    ev: "RESOLUTION_APPROVED",
    actor: "manager@pacioli.local",
    role: "MANAGER",
    detail: "Break #4074 approved · Balanced DEBIT/CREDIT pair ADJ-9F2A1C ($24,610.00)",
  },
  {
    ts: "14:01:58.019",
    ev: "SELF_APPROVAL_BLOCKED",
    actor: "manager@pacioli.local",
    role: "MANAGER",
    detail: "HTTP 403 · maker_id == checker_id rejected by segregation-of-duties guard",
  },
  {
    ts: "13:59:44.904",
    ev: "RECON_COMPLETED",
    actor: "analyst@pacioli.local",
    role: "ANALYST",
    detail: "FT-USCORE · 100,000 trade pairs reconciled in 4,685ms (3,928 breaks, F1 1.00)",
  },
  {
    ts: "13:58:12.230",
    ev: "REPORT_EXPORTED_EXCEL",
    actor: "auditor@pacioli.local",
    role: "AUDITOR",
    detail: "5-sheet formula workbook streamed (Summary, Breaks, Holdings, Alerts, Audit)",
  },
];

const BENCH_ROWS = [
  { label: "Trade pairs reconciled", value: "100,000", meta: "internal ↔ custodian" },
  { label: "Valid rows ingested", value: "199,392", meta: "13.62 s · 14,643 rows/s" },
  { label: "Reconciliation latency", value: "4.69 s", meta: "21,346 trade-pairs/s" },
  { label: "Break classification F1", value: "1.000", meta: "3,928 / 3,928 TP · 0 FP · 0 FN" },
  { label: "Malformed rows isolated", value: "10 / 10", meta: "dead-letter table, 0 aborted" },
  { label: "Pytest suite coverage", value: "90%", meta: "13 passed · 99% recon_engine" },
];

const NAV_PATH = "M 0 92 L 18 86 L 36 89 L 54 78 L 72 80 L 90 66 L 108 71 L 126 57 L 144 61 L 162 49 L 180 52 L 198 41 L 216 44 L 234 32 L 252 37 L 270 24 L 288 29 L 306 18 L 324 21 L 342 12 L 360 14";
const BENCH_PATH = "M 0 92 L 18 90 L 36 88 L 54 84 L 72 86 L 90 79 L 108 81 L 126 73 L 144 75 L 162 67 L 180 70 L 198 62 L 216 64 L 234 56 L 252 59 L 270 50 L 288 53 L 306 46 L 324 48 L 342 41 L 360 43";

function BrandMark({ size = 18 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" aria-hidden="true">
      <rect x="2.5" y="2.5" width="19" height="19" rx="5" stroke="currentColor" strokeWidth="1.5" strokeOpacity="0.9" />
      <path d="M8 15.5L11 12.5L13.5 14.5L16.5 9" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" />
      <line x1="8" y1="8.5" x2="11.5" y2="8.5" stroke="currentColor" strokeWidth="1.4" strokeLinecap="round" strokeOpacity="0.45" />
    </svg>
  );
}

export function LandingPage() {
  const [tab, setTab] = useState<TabKey>("recon");
  const [selectedBreak, setSelectedBreak] = useState<DemoBreak>(DEMO_BREAKS[0]);

  return (
    <div className="min-h-screen bg-[#08090A] text-[#F7F8F8] selection:bg-white/20 selection:text-white">
      {/* Subtle top-edge radial light (no neon blobs) */}
      <div
        className="pointer-events-none fixed inset-x-0 top-0 -z-0 h-[560px]"
        style={{
          background:
            "radial-gradient(60% 55% at 50% 0%, rgba(255,255,255,0.065) 0%, rgba(255,255,255,0.015) 45%, rgba(8,9,10,0) 100%)",
        }}
      />

      {/* Sticky hairline nav */}
      <header className="sticky top-0 z-40 h-14 border-b border-white/[0.06] bg-[#08090A]/80 backdrop-blur-xl">
        <div className="mx-auto flex h-full max-w-[1160px] items-center justify-between px-6">
          <Link href="/" className="flex items-center gap-2 text-[14px] font-medium tracking-[-0.01em] text-[#F7F8F8]">
            <BrandMark size={18} />
            <span>Pacioli</span>
          </Link>

          <nav className="hidden items-center gap-7 text-[13px] text-[#8A8F98] md:flex">
            <a href="#engine" className="transition hover:text-[#F7F8F8]">Engine</a>
            <a href="#controls" className="transition hover:text-[#F7F8F8]">Controls</a>
            <a href="#benchmarks" className="transition hover:text-[#F7F8F8]">Benchmarks</a>
            <a
              href="https://pacioli-two.vercel.app/docs"
              target="_blank"
              rel="noreferrer"
              className="flex items-center gap-1 transition hover:text-[#F7F8F8]"
            >
              API Docs <ArrowUpRight className="h-3 w-3 opacity-60" />
            </a>
          </nav>

          <div className="flex items-center gap-3">
            <Link
              href="/login"
              className="px-2 py-1 text-[13px] text-[#8A8F98] transition hover:text-[#F7F8F8]"
            >
              Sign in
            </Link>
            <Link
              href="/login"
              className="rounded-full bg-[#F7F8F8] px-3.5 py-1.5 text-[12.5px] font-medium text-[#08090A] transition hover:bg-white/90"
            >
              Launch demo
            </Link>
          </div>
        </div>
      </header>

      <main className="relative z-10">
        {/* HERO — left-aligned Linear cadence */}
        <section className="mx-auto max-w-[1160px] px-6 pb-20 pt-20 md:pt-28">
          <div className="max-w-[780px]">
            <a
              href="#benchmarks"
              className="mb-6 inline-flex items-center gap-2 rounded-full border border-white/[0.1] bg-white/[0.03] px-3 py-1 text-[12px] text-[#B4BCD0] transition hover:border-white/[0.2] hover:text-white"
            >
              <span className="h-1.5 w-1.5 rounded-full bg-emerald-400" />
              <span className="font-mono text-[11px] tabular-nums">
                100K trade pairs reconciled in 4.69s · F1 1.000
              </span>
              <ArrowRight className="h-3 w-3 opacity-60" />
            </a>

            <h1 className="text-[40px] font-medium leading-[1.06] tracking-[-0.038em] text-[#F7F8F8] sm:text-[54px] md:text-[62px]">
              The reconciliation system
              <br className="hidden sm:block" /> for modern fund ops.
            </h1>

            <p className="mt-6 max-w-[580px] text-[16px] leading-[1.58] tracking-[-0.01em] text-[#8A8F98] md:text-[18px]">
              Purpose-built for institutional asset managers. Match internal ledgers against
              custodian statements with exact <span className="font-mono text-[15px] text-[#D0D6E0]">Decimal</span> precision,
              database-enforced immutability, and live Value-at-Risk monitoring.
            </p>

            <div className="mt-8 flex flex-wrap items-center gap-3">
              <Link
                href="/login"
                className="inline-flex items-center gap-2 rounded-lg bg-[#F7F8F8] px-4 py-2.5 text-[13.5px] font-medium text-[#08090A] transition hover:bg-white/90"
              >
                Open live workspace
                <ArrowRight className="h-3.5 w-3.5" />
              </Link>
              <a
                href="https://github.com/karambitbarrage15/pacioli"
                target="_blank"
                rel="noreferrer"
                className="inline-flex items-center gap-2 rounded-lg border border-white/[0.1] bg-white/[0.02] px-4 py-2.5 text-[13.5px] font-medium text-[#D0D6E0] transition hover:border-white/[0.2] hover:bg-white/[0.05] hover:text-white"
              >
                View source on GitHub
                <ArrowUpRight className="h-3.5 w-3.5 opacity-60" />
              </a>
            </div>
          </div>

          {/* Interactive product showcase bezel */}
          <div className="mt-16 overflow-hidden rounded-xl border border-white/[0.09] bg-[#0C0D0F] shadow-[0_0_0_1px_rgba(255,255,255,0.03),0_40px_100px_-30px_rgba(0,0,0,0.9)]">
            {/* Window chrome + interactive tabs */}
            <div className="flex flex-wrap items-center justify-between gap-3 border-b border-white/[0.06] bg-[#101114] px-4 py-2.5">
              <div className="flex items-center gap-2 text-[12px] text-[#6E737D]">
                <span className="h-2.5 w-2.5 rounded-full bg-white/[0.12]" />
                <span className="h-2.5 w-2.5 rounded-full bg-white/[0.12]" />
                <span className="h-2.5 w-2.5 rounded-full bg-white/[0.12]" />
                <span className="ml-2 font-mono text-[11px] text-[#8A8F98]">
                  FT-USCORE · production · neon-pg18
                </span>
              </div>

              <div className="flex items-center gap-1 rounded-md border border-white/[0.06] bg-[#08090A] p-0.5 text-[12px]">
                {([
                  { key: "recon", label: "Reconciliation" },
                  { key: "risk", label: "Risk & VaR" },
                  { key: "audit", label: "Audit Trail" },
                ] as const).map((item) => (
                  <button
                    key={item.key}
                    onClick={() => setTab(item.key)}
                    className={`rounded px-2.5 py-1 transition ${
                      tab === item.key
                        ? "bg-white/[0.1] font-medium text-[#F7F8F8]"
                        : "text-[#8A8F98] hover:text-[#D0D6E0]"
                    }`}
                  >
                    {item.label}
                  </button>
                ))}
              </div>
            </div>

            {/* Tab: Reconciliation */}
            {tab === "recon" && (
              <div className="grid grid-cols-1 divide-y divide-white/[0.06] lg:grid-cols-12 lg:divide-x lg:divide-y-0">
                <div className="lg:col-span-8">
                  <div className="grid grid-cols-12 border-b border-white/[0.05] px-5 py-2.5 font-mono text-[10.5px] uppercase tracking-wider text-[#62666D]">
                    <div className="col-span-3">Break</div>
                    <div className="col-span-2">Ticker</div>
                    <div className="col-span-3">Classification</div>
                    <div className="col-span-2 text-right">Delta</div>
                    <div className="col-span-2 text-right">State</div>
                  </div>
                  <div className="divide-y divide-white/[0.05]">
                    {DEMO_BREAKS.map((b) => {
                      const active = b.id === selectedBreak.id;
                      return (
                        <button
                          key={b.id}
                          onClick={() => setSelectedBreak(b)}
                          className={`grid w-full grid-cols-12 items-center px-5 py-3.5 text-left text-[12.5px] transition ${
                            active ? "bg-white/[0.045]" : "hover:bg-white/[0.02]"
                          }`}
                        >
                          <div className="col-span-3 font-mono text-[12px] text-[#B4BCD0]">{b.id}</div>
                          <div className="col-span-2 font-mono font-medium text-[#F7F8F8]">{b.symbol}</div>
                          <div className="col-span-3 flex items-center gap-2">
                            <span
                              className={`h-1.5 w-1.5 rounded-full ${
                                b.severity === "CRITICAL"
                                  ? "bg-rose-400"
                                  : b.severity === "HIGH"
                                  ? "bg-amber-400"
                                  : "bg-sky-400"
                              }`}
                            />
                            <span className="font-mono text-[11px] text-[#8A8F98]">{b.type}</span>
                          </div>
                          <div className="col-span-2 text-right font-mono text-[12px] tabular-nums text-[#D0D6E0]">
                            {b.delta}
                          </div>
                          <div className="col-span-2 text-right font-mono text-[10.5px] text-[#8A8F98]">
                            {b.status === "RESOLVED" ? (
                              <span className="text-emerald-400">RESOLVED</span>
                            ) : b.status === "PENDING_APPROVAL" ? (
                              <span className="text-amber-300">PENDING</span>
                            ) : (
                              <span className="text-rose-300">OPEN</span>
                            )}
                          </div>
                        </button>
                      );
                    })}
                  </div>
                </div>

                {/* Live Diff Inspector */}
                <div className="flex flex-col justify-between bg-[#0E0F12] p-5 lg:col-span-4">
                  <div>
                    <div className="flex items-center justify-between text-[11px] font-mono text-[#62666D]">
                      <span>DIFF INSPECTOR</span>
                      <span className="text-[#B4BCD0]">{selectedBreak.id}</span>
                    </div>
                    <div className="mt-4 space-y-2.5 rounded-lg border border-white/[0.06] bg-[#08090A] p-3.5 font-mono text-[12px] tabular-nums">
                      <div className="flex justify-between">
                        <span className="text-[#62666D]">internal</span>
                        <span className="text-[#D0D6E0]">{selectedBreak.internalPx}</span>
                      </div>
                      <div className="flex justify-between">
                        <span className="text-[#62666D]">custodian</span>
                        <span className="text-[#F7F8F8]">{selectedBreak.custodianPx}</span>
                      </div>
                      <div className="flex justify-between border-t border-white/[0.06] pt-2">
                        <span className="text-[#62666D]">notional_diff</span>
                        <span className="text-rose-300">{selectedBreak.delta}</span>
                      </div>
                    </div>
                    <p className="mt-3.5 text-[12.5px] leading-relaxed text-[#8A8F98]">
                      {selectedBreak.note}
                    </p>
                  </div>
                  <div className="mt-5 flex items-center justify-between border-t border-white/[0.06] pt-3 font-mono text-[10.5px] text-[#62666D]">
                    <span>precision: NUMERIC(20,6)</span>
                    <span className="text-emerald-400">idempotent</span>
                  </div>
                </div>
              </div>
            )}

            {/* Tab: Risk & VaR */}
            {tab === "risk" && (
              <div className="grid grid-cols-1 gap-6 p-6 lg:grid-cols-12">
                <div className="lg:col-span-7">
                  <div className="mb-4 flex items-center justify-between">
                    <span className="text-[12.5px] font-medium text-[#D0D6E0]">
                      NAV vs. SPY benchmark (252 trading days)
                    </span>
                    <span className="font-mono text-[11px] text-[#62666D]">
                      live seeded preview
                    </span>
                  </div>
                  <div className="rounded-lg border border-white/[0.06] bg-[#08090A] p-4">
                    <svg viewBox="0 0 360 110" className="h-44 w-full">
                      {[20, 50, 80].map((y) => (
                        <line key={y} x1="0" y1={y} x2="360" y2={y} stroke="rgba(255,255,255,0.06)" strokeDasharray="3 3" />
                      ))}
                      <path d={BENCH_PATH} fill="none" stroke="rgba(138,143,152,0.55)" strokeWidth="1.4" strokeDasharray="4 4" />
                      <path d={NAV_PATH} fill="none" stroke="#34D399" strokeWidth="2" />
                    </svg>
                    <div className="mt-2 flex items-center gap-5 font-mono text-[10.5px] text-[#62666D]">
                      <span className="flex items-center gap-1.5"><span className="h-0.5 w-3 bg-emerald-400" /> FT-USCORE NAV</span>
                      <span className="flex items-center gap-1.5"><span className="h-0.5 w-3 bg-[#8A8F98]" /> SPY benchmark</span>
                    </div>
                  </div>
                </div>
                <div className="grid grid-cols-2 gap-3 lg:col-span-5">
                  {[
                    { k: "Net Asset Value", v: "$25.70M" },
                    { k: "Ann. Volatility", v: "8.63%" },
                    { k: "Sharpe Ratio", v: "0.85" },
                    { k: "Beta vs SPY", v: "0.51" },
                    { k: "1D 95% Hist VaR", v: "-0.91%", neg: true },
                    { k: "IPS Breaches", v: "1 active", neg: true },
                  ].map((m) => (
                    <div key={m.k} className="rounded-lg border border-white/[0.06] bg-[#08090A] p-3.5">
                      <div className="text-[11px] text-[#62666D]">{m.k}</div>
                      <div className={`mt-1.5 font-mono text-[18px] font-medium tabular-nums ${m.neg ? "text-rose-300" : "text-[#F7F8F8]"}`}>
                        {m.v}
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* Tab: Audit Trail */}
            {tab === "audit" && (
              <div className="divide-y divide-white/[0.05] p-2">
                {AUDIT_FEED.map((row) => (
                  <div key={row.ts} className="flex flex-wrap items-center justify-between gap-2 px-4 py-3.5 font-mono text-[12px]">
                    <div className="flex flex-wrap items-center gap-3">
                      <span className="text-[11px] text-[#62666D] tabular-nums">{row.ts}</span>
                      <span className="rounded border border-white/[0.09] bg-white/[0.03] px-1.5 py-0.5 text-[10.5px] text-[#D0D6E0]">
                        {row.ev}
                      </span>
                      <span className="font-sans text-[12.5px] text-[#8A8F98]">{row.detail}</span>
                    </div>
                    <span className="text-[10.5px] text-[#62666D]">{row.role}</span>
                  </div>
                ))}
              </div>
            )}
          </div>
        </section>

        {/* Minimal engineering spec ribbon (zero fake client logos) */}
        <section className="border-y border-white/[0.06] bg-[#0A0B0D]">
          <div className="mx-auto flex max-w-[1160px] flex-wrap items-center justify-between gap-x-8 gap-y-3 px-6 py-5 font-mono text-[11px] tracking-wider text-[#62666D]">
            <span>NUMERIC(20,6) DECIMAL</span>
            <span>POSTGRES 16/18 TRIGGERS</span>
            <span>JWT + ARGON2 RBAC</span>
            <span>MAKER-CHECKER 403</span>
            <span>IPS-2026 COMPLIANCE</span>
            <span>EXCEL &amp; PDF EXPORT</span>
          </div>
        </section>

        {/* SECTION 1 — 3-Pass Engine */}
        <section id="engine" className="mx-auto max-w-[1160px] px-6 py-24">
          <div className="max-w-[600px]">
            <h2 className="text-[30px] font-medium leading-[1.15] tracking-[-0.03em] text-[#F7F8F8] md:text-[38px]">
              Three deterministic passes. Zero silent drift.
            </h2>
            <p className="mt-4 text-[15.5px] leading-[1.6] text-[#8A8F98]">
              Every money value is stored as exact <span className="font-mono text-[#D0D6E0]">NUMERIC(20,6)</span> and
              processed via lightweight SQLAlchemy Core tuples—eliminating floating-point breaks and ORM memory bloat.
            </p>
          </div>

          <div className="mt-12 grid grid-cols-1 gap-px overflow-hidden rounded-xl border border-white/[0.08] bg-white/[0.06] md:grid-cols-3">
            {[
              {
                step: "PASS 01",
                title: "Duplicate sweep",
                body: "Detects repeated custodian references per external trade ID before matching begins, isolating duplicate feeds immediately.",
              },
              {
                step: "PASS 02",
                title: "Tolerance matching",
                body: "Compares quantity, execution price against a configurable 1 bps / $0.01 threshold, and T+1 settlement dates.",
              },
              {
                step: "PASS 03",
                title: "Orphan & DLQ routing",
                body: "Flags missing internal or custodian legs via SHA-256 break fingerprints while routing malformed rows to rejected_rows.",
              },
            ].map((card) => (
              <div key={card.step} className="bg-[#0C0D0F] p-7">
                <div className="font-mono text-[11px] tracking-widest text-[#62666D]">{card.step}</div>
                <h3 className="mt-3 text-[17px] font-medium tracking-[-0.015em] text-[#F7F8F8]">
                  {card.title}
                </h3>
                <p className="mt-2.5 text-[14px] leading-[1.6] text-[#8A8F98]">{card.body}</p>
              </div>
            ))}
          </div>
        </section>

        {/* SECTION 2 — Database-enforced controls */}
        <section id="controls" className="mx-auto max-w-[1160px] border-t border-white/[0.06] px-6 py-24">
          <div className="grid grid-cols-1 gap-12 lg:grid-cols-12 lg:items-start">
            <div className="lg:col-span-5">
              <div className="inline-flex items-center gap-2 font-mono text-[11px] uppercase tracking-widest text-[#62666D]">
                <Lock className="h-3.5 w-3.5" />
                Regulated controls
              </div>
              <h2 className="mt-3 text-[30px] font-medium leading-[1.15] tracking-[-0.03em] text-[#F7F8F8] md:text-[36px]">
                Immutability enforced where apps can&apos;t bypass it.
              </h2>
              <p className="mt-4 text-[15px] leading-[1.6] text-[#8A8F98]">
                Even direct SQL mutations against posted ledger or audit rows are aborted by PostgreSQL triggers.
                Every approved adjustment writes a balanced <span className="font-mono text-[#D0D6E0]">DEBIT</span> /{" "}
                <span className="font-mono text-[#D0D6E0]">CREDIT</span> pair in one transaction.
              </p>

              <ul className="mt-7 space-y-3 text-[13.5px] text-[#B4BCD0]">
                {[
                  "ANALYST proposes break fixes; AUDITOR stays read-only",
                  "MANAGER approves or rejects with mandatory audit notes",
                  "Self-approval (maker_id == checker_id) hard-blocked with HTTP 403",
                ].map((line) => (
                  <li key={line} className="flex items-start gap-2.5">
                    <Check className="mt-0.5 h-4 w-4 shrink-0 text-emerald-400" />
                    <span>{line}</span>
                  </li>
                ))}
              </ul>
            </div>

            <div className="space-y-4 lg:col-span-7">
              <div className="overflow-hidden rounded-xl border border-white/[0.08] bg-[#0C0D0F]">
                <div className="flex items-center gap-2 border-b border-white/[0.06] bg-[#101114] px-4 py-2.5 font-mono text-[11px] text-[#62666D]">
                  <Terminal className="h-3.5 w-3.5" />
                  postgres_trigger.sql
                </div>
                <pre className="overflow-x-auto p-5 font-mono text-[12px] leading-[1.7] text-[#B4BCD0]">
{`CREATE OR REPLACE FUNCTION prevent_immutable_mutation()
RETURNS TRIGGER AS $$
BEGIN
  RAISE EXCEPTION '% is immutable and cannot be modified',
    TG_TABLE_NAME;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_ledger_entries_immutable
BEFORE UPDATE OR DELETE ON ledger_entries
FOR EACH ROW EXECUTE FUNCTION prevent_immutable_mutation();`}
                </pre>
              </div>

              <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-white/[0.08] bg-[#0C0D0F] px-5 py-4 text-[12.5px]">
                <div className="flex items-center gap-2 text-[#D0D6E0]">
                  <GitBranch className="h-4 w-4 text-[#8A8F98]" />
                  <span className="font-mono">OPEN</span>
                  <span className="text-[#62666D]">→</span>
                  <span className="font-mono text-amber-300">PENDING_APPROVAL</span>
                  <span className="text-[#62666D]">→</span>
                  <span className="font-mono text-emerald-400">RESOLVED + ADJ PAIR</span>
                </div>
                <span className="font-mono text-[11px] text-[#62666D]">atomic commit</span>
              </div>
            </div>
          </div>
        </section>

        {/* SECTION 3 — Verified Benchmarks */}
        <section id="benchmarks" className="mx-auto max-w-[1160px] border-t border-white/[0.06] px-6 py-24">
          <div className="flex flex-wrap items-end justify-between gap-4">
            <div>
              <h2 className="text-[30px] font-medium leading-[1.15] tracking-[-0.03em] text-[#F7F8F8] md:text-[36px]">
                Measured, not estimated.
              </h2>
              <p className="mt-3 text-[15px] text-[#8A8F98]">
                Reproducible output from <span className="font-mono text-[#D0D6E0]">docs/benchmarks.json</span> on 100,000 synthetic trade pairs.
              </p>
            </div>
            <a
              href="https://github.com/karambitbarrage15/pacioli/blob/master/docs/benchmarks.json"
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-1.5 font-mono text-[12px] text-[#B4BCD0] transition hover:text-white"
            >
              inspect benchmarks.json <ArrowUpRight className="h-3.5 w-3.5" />
            </a>
          </div>

          <div className="mt-10 grid grid-cols-1 gap-px overflow-hidden rounded-xl border border-white/[0.08] bg-white/[0.06] sm:grid-cols-2 lg:grid-cols-3">
            {BENCH_ROWS.map((row) => (
              <div key={row.label} className="bg-[#0C0D0F] p-6">
                <div className="text-[12.5px] text-[#8A8F98]">{row.label}</div>
                <div className="mt-2 font-mono text-[28px] font-medium tracking-[-0.03em] tabular-nums text-[#F7F8F8]">
                  {row.value}
                </div>
                <div className="mt-1 font-mono text-[11px] text-[#62666D]">{row.meta}</div>
              </div>
            ))}
          </div>
        </section>

        {/* Bottom CTA */}
        <section className="mx-auto max-w-[1160px] border-t border-white/[0.06] px-6 py-24">
          <div className="flex flex-col items-start justify-between gap-8 md:flex-row md:items-end">
            <div>
              <h2 className="text-[32px] font-medium leading-[1.1] tracking-[-0.035em] text-[#F7F8F8] md:text-[42px]">
                Built for accuracy.
                <br />
                Ready to inspect.
              </h2>
              <p className="mt-4 max-w-[460px] text-[15px] text-[#8A8F98]">
                Test segregation of duties directly in the live workspace with pre-seeded
                Analyst, Manager, and Auditor accounts.
              </p>
            </div>
            <div className="flex flex-wrap gap-2.5">
              {(["ANALYST", "MANAGER", "AUDITOR"] as const).map((role) => (
                <Link
                  key={role}
                  href={`/login?role=${role}`}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-white/[0.1] bg-white/[0.03] px-3.5 py-2 font-mono text-[12px] text-[#D0D6E0] transition hover:border-white/[0.25] hover:bg-white/[0.07] hover:text-white"
                >
                  {role}
                  <ArrowRight className="h-3 w-3 opacity-60" />
                </Link>
              ))}
            </div>
          </div>
        </section>
      </main>

      {/* Minimal footer */}
      <footer className="border-t border-white/[0.06] bg-[#08090A]">
        <div className="mx-auto flex max-w-[1160px] flex-wrap items-center justify-between gap-4 px-6 py-8 text-[12.5px] text-[#62666D]">
          <div className="flex items-center gap-2 text-[#8A8F98]">
            <ShieldCheck className="h-4 w-4" />
            <span>Pacioli · Named after Luca Pacioli (1494)</span>
          </div>
          <div className="flex items-center gap-6">
            <Link href="/login" className="transition hover:text-[#F7F8F8]">Workspace</Link>
            <a href="https://pacioli-two.vercel.app/docs" target="_blank" rel="noreferrer" className="transition hover:text-[#F7F8F8]">
              API Docs
            </a>
            <a href="https://github.com/karambitbarrage15/pacioli" target="_blank" rel="noreferrer" className="transition hover:text-[#F7F8F8]">
              GitHub
            </a>
          </div>
        </div>
      </footer>
    </div>
  );
}
