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
      .catch(() => {});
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
      <div
        className="pointer-events-none fixed inset-x-0 top-0 h-[480px]"
        style={{
          background:
            "radial-gradient(50% 50% at 50% 0%, rgba(255,255,255,0.06) 0%, rgba(8,9,10,0) 100%)",
        }}
      />

      <div className="relative mx-auto flex min-h-screen max-w-[1160px] flex-col px-6 py-6">
        <div className="flex items-center justify-between">
          <Link
            href="/"
            className="inline-flex items-center gap-2 text-[13px] text-[#8A8F98] transition hover:text-[#F7F8F8]"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            Back to Pacioli
          </Link>
          <span className="font-mono text-[11px] text-[#62666D]">JWT · Argon2 · RBAC</span>
        </div>

        <div className="flex flex-1 items-center justify-center py-12">
          <div className="w-full max-w-[400px] rounded-2xl border border-white/[0.09] bg-[#0C0D0F] p-7 shadow-[0_30px_90px_-30px_rgba(0,0,0,0.9)]">
            <div className="mb-6">
              <div className="mb-3 inline-flex h-9 w-9 items-center justify-center rounded-lg border border-white/[0.1] bg-white/[0.04]">
                <svg width={18} height={18} viewBox="0 0 24 24" fill="none" aria-hidden="true">
                  <rect x="2.5" y="2.5" width="19" height="19" rx="5" stroke="currentColor" strokeWidth="1.5" />
                  <path d="M8 15.5L11 12.5L13.5 14.5L16.5 9" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" />
                </svg>
              </div>
              <h1 className="text-[20px] font-medium tracking-[-0.025em] text-[#F7F8F8]">
                Sign in to Pacioli
              </h1>
              <p className="mt-1 text-[13px] text-[#8A8F98]">
                Portfolio risk, trade reconciliation &amp; compliance
              </p>
            </div>

            <form onSubmit={handleSubmit} className="space-y-3.5">
              <div>
                <label className="mb-1.5 block text-[12px] font-medium text-[#B4BCD0]">
                  Work email
                </label>
                <input
                  type="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  required
                  className="w-full rounded-lg border border-white/[0.1] bg-[#08090A] px-3 py-2 text-[13.5px] text-[#F7F8F8] outline-none transition focus:border-white/[0.3]"
                />
              </div>
              <div>
                <label className="mb-1.5 block text-[12px] font-medium text-[#B4BCD0]">
                  Password
                </label>
                <input
                  type="password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  required
                  className="w-full rounded-lg border border-white/[0.1] bg-[#08090A] px-3 py-2 text-[13.5px] text-[#F7F8F8] outline-none transition focus:border-white/[0.3]"
                />
              </div>

              {error && (
                <div className="rounded-lg border border-rose-500/30 bg-rose-500/10 px-3 py-2 text-[12px] text-rose-200">
                  {error}
                </div>
              )}

              <button
                type="submit"
                disabled={busy}
                className="flex w-full items-center justify-center gap-2 rounded-lg bg-[#F7F8F8] py-2.5 text-[13.5px] font-medium text-[#08090A] transition hover:bg-white/90 disabled:opacity-60"
              >
                <Lock className="h-3.5 w-3.5" />
                {busy ? "Authenticating..." : "Continue to workspace"}
              </button>
            </form>

            {demos.length > 0 && (
              <div className="mt-6 border-t border-white/[0.06] pt-5">
                <div className="mb-2.5 font-mono text-[10.5px] uppercase tracking-wider text-[#62666D]">
                  Demo roles (maker-checker RBAC)
                </div>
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
                        className={`flex w-full items-center justify-between rounded-lg border px-3 py-2 text-left transition ${
                          selected
                            ? "border-white/[0.22] bg-white/[0.06]"
                            : "border-white/[0.07] bg-white/[0.02] hover:border-white/[0.16] hover:bg-white/[0.04]"
                        }`}
                      >
                        <div>
                          <div className="text-[12.5px] font-medium text-[#F7F8F8]">
                            {d.full_name}
                          </div>
                          <div className="font-mono text-[10.5px] text-[#62666D]">
                            {d.email}
                          </div>
                        </div>
                        <span className="rounded border border-white/[0.1] bg-white/[0.04] px-2 py-0.5 font-mono text-[10px] font-medium text-[#D0D6E0]">
                          {d.role}
                        </span>
                      </button>
                    );
                  })}
                </div>
              </div>
            )}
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
