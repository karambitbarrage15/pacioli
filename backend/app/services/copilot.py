from __future__ import annotations

import re
from decimal import Decimal
from pathlib import Path
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.ledger import Fund, Security
from app.models.recon import ComplianceAlert, ReconBreak, ReconRun
from app.services.compliance_engine import evaluate_compliance_rules
from app.services.risk_engine import compute_fund_risk_snapshot

_CANDIDATE_POLICIES = [
    Path(__file__).resolve().parents[2] / "docs" / "fund_policy.md",
    Path(__file__).resolve().parents[3] / "docs" / "fund_policy.md",
]
POLICY_PATH = next((p for p in _CANDIDATE_POLICIES if p.exists()), _CANDIDATE_POLICIES[0])


def _load_policy_sections() -> list[dict[str, str]]:
    if not POLICY_PATH.exists():
        return []
    text = POLICY_PATH.read_text(encoding="utf-8")
    sections: list[dict[str, str]] = []
    for block in re.split(r"\n(?=## )", text):
        if block.startswith("## "):
            lines = block.strip().splitlines()
            heading = lines[0].replace("## ", "").strip()
            ref = heading.split(":")[0].strip()
            body = " ".join(l.strip() for l in lines[1:] if l.strip())
            sections.append({"ref": ref, "heading": heading, "body": body})
    return sections


def _retrieve_policy_clauses(query: str, max_hits: int = 2) -> list[dict[str, str]]:
    sections = _load_policy_sections()
    q_tokens = set(re.findall(r"[a-z0-9]+", query.lower()))
    scored = []
    for sec in sections:
        hay = f"{sec['heading']} {sec['body']}".lower()
        h_tokens = set(re.findall(r"[a-z0-9]+", hay))
        overlap = len(q_tokens & h_tokens)
        if overlap > 0:
            scored.append((overlap, sec))
    scored.sort(key=lambda x: x[0], reverse=True)
    return [s for _, s in scored[:max_hits]]


def _tool_compliance_summary(db: Session, fund: Fund) -> dict[str, Any]:
    risk = compute_fund_risk_snapshot(db, fund)
    alerts = evaluate_compliance_rules(db, fund=fund, risk_snapshot=risk)
    return {
        "tool": "get_compliance_summary",
        "fund_code": fund.code,
        "as_of_date": risk["as_of_date"],
        "nav": risk["nav"],
        "cash_pct": risk["cash_pct"],
        "breaches": [
            {
                "subject": a.subject,
                "actual_pct": float(a.actual_pct),
                "threshold_pct": float(a.threshold_pct),
                "delta_pct": float(a.delta_pct),
                "severity": a.severity,
                "policy_ref": a.policy_ref,
                "message": a.message,
            }
            for a in alerts
        ],
    }


def _tool_break_summary(db: Session, fund: Fund, break_type: str | None = None, min_notional: float = 0.0) -> dict[str, Any]:
    q = select(ReconBreak).where(ReconBreak.fund_id == fund.id, ReconBreak.status == "OPEN")
    if break_type:
        q = q.where(ReconBreak.break_type == break_type)
    if min_notional > 0:
        q = q.where(ReconBreak.notional_diff >= Decimal(str(min_notional)))

    rows = list(db.scalars(q.order_by(ReconBreak.notional_diff.desc()).limit(5)).all())
    count_q = select(func.count(ReconBreak.id), func.coalesce(func.sum(ReconBreak.notional_diff), 0)).where(
        ReconBreak.fund_id == fund.id,
        ReconBreak.status == "OPEN",
    )
    if break_type:
        count_q = count_q.where(ReconBreak.break_type == break_type)
    if min_notional > 0:
        count_q = count_q.where(ReconBreak.notional_diff >= Decimal(str(min_notional)))
    total_cnt, total_notional = db.execute(count_q).one()

    sec_map = {s.id: s.symbol for s in db.scalars(select(Security)).all()}
    latest_run = db.scalar(select(ReconRun).where(ReconRun.fund_id == fund.id).order_by(ReconRun.created_at.desc()))

    return {
        "tool": "query_open_breaks",
        "fund_code": fund.code,
        "filter_break_type": break_type or "ALL",
        "filter_min_notional": min_notional,
        "open_count": int(total_cnt or 0),
        "total_notional_diff": round(float(total_notional or 0), 2),
        "latest_match_rate_pct": float(latest_run.match_rate_pct) if latest_run else None,
        "top_breaks": [
            {
                "id": b.id,
                "symbol": sec_map.get(b.security_id, "N/A"),
                "break_type": b.break_type,
                "severity": b.severity,
                "notional_diff": float(b.notional_diff),
                "detail": b.detail,
            }
            for b in rows
        ],
    }


def _tool_risk_metrics(db: Session, fund: Fund) -> dict[str, Any]:
    r = compute_fund_risk_snapshot(db, fund)
    return {
        "tool": "get_risk_metrics",
        "fund_code": fund.code,
        "as_of_date": r["as_of_date"],
        "nav": r["nav"],
        "annualized_volatility_pct": r["annualized_volatility_pct"],
        "sharpe_ratio": r["sharpe_ratio"],
        "beta": r["beta"],
        "max_drawdown_pct": r["max_drawdown_pct"],
        "var_95_hist_pct": r["var_95_hist_pct"],
        "var_95_mc_pct": r["var_95_mc_pct"],
        "var_95_hist_usd": r["var_95_hist_usd"],
        "var_95_mc_usd": r["var_95_mc_usd"],
    }


def answer_copilot_query(db: Session, *, fund: Fund, question: str) -> dict[str, Any]:
    """
    Strictly grounded copilot: routes every numeric question to typed SQL/Python service tools
    and cites IPS policy clauses from docs/fund_policy.md. Never invents or calculates numbers in free text.
    """
    settings = get_settings()
    q_lower = question.lower().strip()
    tool_results: list[dict[str, Any]] = []
    citations = _retrieve_policy_clauses(question)
    lines: list[str] = []

    asks_compliance = any(k in q_lower for k in ("breach", "compliance", "concentration", "sector", "cash", "limit", "policy", "cap"))
    asks_breaks = any(k in q_lower for k in ("break", "recon", "mismatch", "price", "qty", "quantity", "duplicate", "settlement", "missing"))
    asks_risk = any(k in q_lower for k in ("var", "risk", "sharpe", "beta", "drawdown", "volatility", "nav", "pnl"))

    if asks_compliance:
        res = _tool_compliance_summary(db, fund)
        tool_results.append(res)
        if res["breaches"]:
            lines.append(f"**{fund.code}** currently has **{len(res['breaches'])} active compliance breach(es)** as of {res['as_of_date']}:")
            for b in res["breaches"]:
                lines.append(f"- {b['message']} _(Ref: {b['policy_ref']}, Severity: {b['severity']})_")
        else:
            lines.append(f"**{fund.code}** has **0 active compliance breaches** as of {res['as_of_date']} (Cash buffer: {res['cash_pct']:.2f}%).")

    if asks_breaks:
        btype = None
        for candidate, token in [
            ("PRICE_BREAK", "price"),
            ("QTY_BREAK", "qty"),
            ("QTY_BREAK", "quantity"),
            ("DUPLICATE", "duplicate"),
            ("SETTLEMENT_DELAY", "settlement"),
            ("MISSING_IN_CUSTODIAN", "missing"),
        ]:
            if token in q_lower:
                btype = candidate
                break

        min_notional = 0.0
        m = re.search(r"(?:>|over|above)\s*\$?\s*([\d,]+(?:\.\d+)?)", q_lower)
        if m:
            min_notional = float(m.group(1).replace(",", ""))

        res = _tool_break_summary(db, fund, break_type=btype, min_notional=min_notional)
        tool_results.append(res)
        match_str = f" (latest match rate: {res['latest_match_rate_pct']:.2f}%)" if res["latest_match_rate_pct"] is not None else ""
        filter_desc = f" matching `{btype}`" if btype else ""
        if min_notional > 0:
            filter_desc += f" over ${min_notional:,.0f}"
        lines.append(
            f"**Open Reconciliation Exceptions{filter_desc}:** {res['open_count']} break(s) totaling **${res['total_notional_diff']:,.2f}** notional exposure{match_str}."
        )
        for tb in res["top_breaks"]:
            lines.append(f"- `#{tb['id']}` ({tb['symbol']}, {tb['break_type']}, {tb['severity']}): ${tb['notional_diff']:,.2f} — {tb['detail']}")

    if asks_risk:
        res = _tool_risk_metrics(db, fund)
        tool_results.append(res)
        lines.append(
            f"**Risk Snapshot ({fund.code}, {res['as_of_date']}):** NAV **${res['nav']:,.2f}**, "
            f"Ann. Vol **{res['annualized_volatility_pct']:.2f}%**, Sharpe **{res['sharpe_ratio']:.2f}**, "
            f"Beta **{res['beta']:.2f}**, Max Drawdown **-{res['max_drawdown_pct']:.2f}%**."
        )
        lines.append(
            f"- 1-Day 95% VaR: Historical **-{res['var_95_hist_pct']:.2f}% (${res['var_95_hist_usd']:,.0f})** | "
            f"Monte Carlo **-{res['var_95_mc_pct']:.2f}% (${res['var_95_mc_usd']:,.0f})**."
        )

    if not tool_results:
        return {
            "answer": (
                "I can only answer questions backed by Pacioli's live reconciliation, risk, compliance, "
                "and IPS policy data. Try asking:\n"
                "- *Why did the fund breach concentration limits?*\n"
                "- *Summarize open price breaks > $5,000*\n"
                "- *What is the current 95% VaR and Sharpe ratio?*"
            ),
            "mode": "deterministic-grounded",
            "llm_configured": bool(settings.openai_api_key),
            "tool_calls": [],
            "citations": citations,
        }

    if citations:
        lines.append("\n**Cited Policy Clauses:**")
        for c in citations:
            lines.append(f"- **{c['ref']}:** {c['body']}")

    return {
        "answer": "\n".join(lines),
        "mode": "deterministic-grounded" if not settings.openai_api_key else "hybrid-grounded",
        "llm_configured": bool(settings.openai_api_key),
        "tool_calls": tool_results,
        "citations": citations,
    }
