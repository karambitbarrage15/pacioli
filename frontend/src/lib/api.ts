export const API_BASE =
  process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1";

export interface User {
  id: number;
  email: string;
  full_name: string;
  role: "ANALYST" | "MANAGER" | "AUDITOR";
  is_active: boolean;
}

export interface Fund {
  id: number;
  code: string;
  name: string;
  base_currency: string;
  benchmark_symbol: string;
  inception_cash: string;
  strategy: string;
}

export interface ReconBreakItem {
  id: number;
  recon_run_id: string;
  fund_id: number;
  fund_code: string;
  symbol: string;
  break_type: string;
  severity: string;
  status: string;
  external_trade_id: string;
  internal_qty: string | null;
  custodian_qty: string | null;
  internal_price: string | null;
  custodian_price: string | null;
  internal_settle_date: string | null;
  custodian_settle_date: string | null;
  notional_diff: string;
  detail: string;
  created_at: string;
  resolved_at: string | null;
  pending_resolution_id: number | null;
  pending_action: string | null;
  pending_maker_id: number | null;
}

export interface ReconQueueResponse {
  items: ReconBreakItem[];
  total: number;
  page: number;
  page_size: number;
  summary: {
    filtered_total_notional: number;
    open_count: number;
    pending_approval_count: number;
    resolved_count: number;
    waived_count: number;
  };
}

export interface AuditEventItem {
  id: number;
  event_type: string;
  entity_type: string;
  entity_id: string;
  actor_email: string | null;
  actor_role: string | null;
  summary: string;
  payload_json: string | null;
  created_at: string;
}

export interface RiskSnapshot {
  fund_code: string;
  fund_name: string;
  benchmark_symbol: string;
  as_of_date: string;
  nav: number;
  cash_balance: number;
  cash_pct: number;
  invested_value: number;
  daily_pnl: number;
  cumulative_return_pct: number;
  annualized_volatility_pct: number;
  sharpe_ratio: number;
  beta: number;
  max_drawdown_pct: number;
  var_95_hist_pct: number;
  var_99_hist_pct: number;
  var_95_mc_pct: number;
  var_99_mc_pct: number;
  var_95_hist_usd: number;
  var_95_mc_usd: number;
  data_quality_notes: string[];
  holdings: Array<{
    symbol: string;
    name: string;
    sector: string;
    quantity: string;
    last_price: string;
    market_value: string;
    weight_pct: string;
    unrealized_pnl: string;
  }>;
  sector_exposure: Record<string, number>;
  nav_series: Array<{
    date: string;
    nav: number;
    benchmark_norm: number;
    daily_return_pct: number;
    drawdown_pct: number;
  }>;
  return_histogram: Array<{
    bin_label: string;
    midpoint_pct: number;
    count: number;
  }>;
  compliance_alerts: Array<{
    id: number;
    subject: string;
    actual_pct: string;
    threshold_pct: string;
    delta_pct: string;
    severity: string;
    status: string;
    message: string;
    policy_ref: string;
  }>;
}

export interface OverviewData {
  fund: Fund;
  as_of_date: string;
  nav: number;
  daily_pnl: number;
  cash_pct: number;
  sharpe_ratio: number;
  var_95_hist_pct: number;
  var_95_hist_usd: number;
  total_trades: number;
  latest_match_rate_pct: number;
  last_recon_duration_ms: number;
  open_breaks: number;
  pending_approvals: number;
  resolved_breaks: number;
  open_break_notional: number;
  active_compliance_alerts: number;
  break_breakdown: Record<string, number>;
  nav_series_preview: Array<{
    date: string;
    nav: number;
    benchmark_norm: number;
  }>;
  recent_audit: Array<{
    id: number;
    event_type: string;
    summary: string;
    actor_email: string | null;
    actor_role: string | null;
    created_at: string;
  }>;
  top_alerts: Array<{
    id: number;
    subject: string;
    severity: string;
    policy_ref: string;
    message: string;
  }>;
}

export function getStoredToken(): string | null {
  if (typeof window === "undefined") return null;
  return localStorage.getItem("pacioli_token");
}

export async function apiFetch<T>(
  path: string,
  options: RequestInit = {}
): Promise<T> {
  const token = getStoredToken();
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...((options.headers as Record<string, string>) || {}),
  };
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }
  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
    cache: "no-store",
  });
  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const err = await res.json();
      detail = err.detail || detail;
    } catch {
      // ignore non-json body
    }
    throw new Error(detail);
  }
  return res.json() as Promise<T>;
}

export async function downloadReport(
  fundCode: string,
  kind: "excel" | "pdf"
): Promise<void> {
  const token = getStoredToken();
  const res = await fetch(`${API_BASE}/reports/${fundCode}/${kind}`, {
    headers: token ? { Authorization: `Bearer ${token}` } : {},
  });
  if (!res.ok) {
    throw new Error(`Export failed (${res.status})`);
  }
  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download =
    kind === "excel"
      ? `pacioli_${fundCode.toLowerCase()}_compliance.xlsx`
      : `pacioli_${fundCode.toLowerCase()}_executive.pdf`;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

export function fmtUsd(v: number | string | null | undefined, showCents = false): string {
  const num = Number(v ?? 0);
  const digits = showCents || Math.abs(num) < 1000 ? 2 : 0;
  return new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: "USD",
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  }).format(num);
}

export function fmtPrice(v: number | string | null | undefined, decimals = 4): string {
  if (v === null || v === undefined || v === "") return "—";
  return `$${Number(v).toFixed(decimals)}`;
}
