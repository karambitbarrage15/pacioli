"use client";

import React, { Suspense, useEffect, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { ArrowLeft, Lock } from "lucide-react";
import { useAuth } from "@/lib/auth";
import { apiFetch } from "@/lib/api";

interface DemoAccount {
  email: string;
  password: string;
  role: string;
  full_name: string;
}

function LoginFormInner() {
  const { login, user } = useAuth();
  const router = useRouter();
  const params = useSearchParams();
  const [email, setEmail] = useState("analyst@pacioli.local");
  const [password, setPassword] = useState("Pacioli123!");
  const [demos, setDemos] = useState<DemoAccount[]>([]);
  const [demoErr, setDemoErr] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (user) router.replace("/");
  }, [user, router]);

  useEffect(() => {
    apiFetch<DemoAccount[]>("/auth/demo-accounts")
      .then((list) => {
        setDemos(list);
        const wanted = params.get("role")?.toUpperCase();
        if (wanted) {
          const hit = list.find((d) => d.role === wanted);
          if (hit) {
            setEmail(hit.email);
            setPassword(hit.password);
          }
        }
      })
      .catch(() => {
        setDemoErr("Could not reach API to load demo roles. Check backend status.");
      });
  }, [params]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      await login(email, password);
      router.replace("/");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Login failed");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="min-h-screen bg-[#08090A] text-[#F7F8F8]">
      <div className="relative mx-auto flex min-h-screen max-w-[1160px] flex-col px-6 py-6">
        <div className="flex items-center justify-between">
          <Link
            href="/"
            className="inline-flex items-center gap-2 rounded px-1 py-0.5 text-[13px] text-[#9BA1AB] transition hover:text-[#F7F8F8] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-white/40"
          >
            <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
            Back to Pacioli
          </Link>
          <span className="font-mono text-[11px] text-[#8A8F98]">JWT · Argon2 · RBAC</span>
        </div>

        <div className="flex flex-1 items-center justify-center py-12">
          <div className="w-full max-w-[400px] rounded-2xl border border-white/[0.1] bg-[#0C0D0F] p-7 shadow-[0_30px_90px_-30px_rgba(0,0,0,0.9)]">
            <div className="mb-6">
              <div className="mb-3 inline-flex h-9 w-9 items-center justify-center rounded-lg border border-white/[0.12] bg-white/[0.04]">
                <svg width={18} height={18} viewBox="0 0 24 24" fill="none" aria-hidden="true">
                  <rect x="2.5" y="2.5" width="19" height="19" rx="5" stroke="currentColor" strokeWidth="1.5" />
                  <path d="M8 15.5L11 12.5L13.5 14.5L16.5 9" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" />
                  <line x1="8" y1="8.5" x2="11.5" y2="8.5" stroke="currentColor" strokeWidth="1.4" strokeLinecap="round" strokeOpacity="0.45" />
                </svg>
              </div>
              <h1 className="text-[20px] font-medium tracking-[-0.025em] text-[#F7F8F8]">
                Sign in to Pacioli
              </h1>
              <p className="mt-1 text-[13px] text-[#9BA1AB]">
                Portfolio risk, trade reconciliation &amp; compliance
              </p>
            </div>

            <form onSubmit={handleSubmit} className="space-y-3.5">
              <div>
                <label htmlFor="login-email" className="mb-1.5 block text-[12px] font-medium text-[#D0D6E0]">
                  Work email
                </label>
                <input
                  id="login-email"
                  type="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  required
                  className="w-full rounded-lg border border-white/[0.12] bg-[#08090A] px-3 py-2 text-[13.5px] text-[#F7F8F8] transition focus-visible:border-white/[0.35] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-white/30"
                />
              </div>
              <div>
                <label htmlFor="login-password" className="mb-1.5 block text-[12px] font-medium text-[#D0D6E0]">
                  Password
                </label>
                <input
                  id="login-password"
                  type="password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  required
                  className="w-full rounded-lg border border-white/[0.12] bg-[#08090A] px-3 py-2 text-[13.5px] text-[#F7F8F8] transition focus-visible:border-white/[0.35] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-white/30"
                />
              </div>

              {error && (
                <div role="alert" className="rounded-lg border border-rose-500/30 bg-rose-500/10 px-3 py-2 text-[12px] text-rose-200">
                  {error}
                </div>
              )}

              <button
                type="submit"
                disabled={busy}
                className="flex w-full items-center justify-center gap-2 rounded-lg bg-[#F7F8F8] py-2.5 text-[13.5px] font-medium text-[#08090A] transition hover:bg-white/90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-white/60 disabled:opacity-60"
              >
                <Lock className="h-3.5 w-3.5" aria-hidden="true" />
                {busy ? "Authenticating..." : "Continue to workspace"}
              </button>
            </form>

            <div className="mt-6 border-t border-white/[0.07] pt-5">
              <div className="mb-2.5 font-mono text-[10.5px] uppercase tracking-wider text-[#8A8F98]">
                Demo roles (maker-checker RBAC)
              </div>
              {demoErr && (
                <div role="alert" className="rounded-lg border border-amber-500/30 bg-amber-500/10 px-3 py-2 text-[11.5px] text-amber-200">
                  {demoErr}
                </div>
              )}
              {demos.length > 0 && (
                <div className="space-y-1.5">
                  {demos.map((d) => {
                    const selected = email === d.email;
                    return (
                      <button
                        key={d.email}
                        type="button"
                        onClick={() => {
                          setEmail(d.email);
                          setPassword(d.password);
                        }}
                        aria-pressed={selected}
                        className={`flex w-full items-center justify-between rounded-lg border px-3 py-2 text-left transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-white/50 ${
                          selected
                            ? "border-white/[0.26] bg-white/[0.07]"
                            : "border-white/[0.08] bg-white/[0.02] hover:border-white/[0.18] hover:bg-white/[0.045]"
                        }`}
                      >
                        <div>
                          <div className="text-[12.5px] font-medium text-[#F7F8F8]">
                            {d.full_name}
                          </div>
                          <div className="font-mono text-[10.5px] text-[#8A8F98]">
                            {d.email}
                          </div>
                        </div>
                        <span className="rounded border border-white/[0.12] bg-white/[0.05] px-2 py-0.5 font-mono text-[10px] font-medium text-[#E5E7EB]">
                          {d.role}
                        </span>
                      </button>
                    );
                  })}
                </div>
              )}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

export default function LoginPage() {
  return (
    <Suspense fallback={<div className="min-h-screen bg-[#08090A]" />}>
      <LoginFormInner />
    </Suspense>
  );
}
