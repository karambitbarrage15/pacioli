"use client";

import React, { createContext, useContext, useEffect, useState } from "react";
import { apiFetch, User } from "@/lib/api";

interface AuthContextValue {
  user: User | null;
  loading: boolean;
  fundCode: string;
  setFundCode: (code: string) => void;
  login: (email: string, password: string) => Promise<void>;
  logout: () => void;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);
  const [fundCode, setFundCode] = useState("FT-USCORE");

  useEffect(() => {
    const token = localStorage.getItem("clearline_token");
    if (!token) {
      setLoading(false);
      return;
    }
    apiFetch<User>("/auth/me")
      .then((u) => setUser(u))
      .catch(() => {
        localStorage.removeItem("clearline_token");
        setUser(null);
      })
      .finally(() => setLoading(false));
  }, []);

  const login = async (email: string, password: string) => {
    const res = await apiFetch<{ access_token: string; user: User }>("/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    });
    localStorage.setItem("clearline_token", res.access_token);
    setUser(res.user);
  };

  const logout = () => {
    localStorage.removeItem("clearline_token");
    setUser(null);
  };

  return (
    <AuthContext.Provider
      value={{ user, loading, fundCode, setFundCode, login, logout }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}
