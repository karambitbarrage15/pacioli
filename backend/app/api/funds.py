from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.security import get_current_user
from app.models.ledger import Fund, LedgerEntry, User
from app.models.recon import AuditEvent, ComplianceAlert, ReconBreak, ReconRun
from app.schemas.recon import FundResponse
from app.services.compliance_engine import evaluate_compliance_rules
from app.services.risk_engine import compute_fund_risk_snapshot

router = APIRouter(tags=["funds"])


@router.get("/funds", response_model=list[FundResponse])
def list_funds(
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    return list(db.scalars(select(Fund).order_by(Fund.code.asc())).all())


@router.get("/overview")
def get_overview(
    fund_code: str = Query(default="FT-USCORE"),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    fund = db.scalar(select(Fund).where(Fund.code == fund_code.upper()))
    if not fund:
        raise HTTPException(status_code=404, detail=f"Fund '{fund_code}' not found")

    risk = compute_fund_risk_snapshot(db, fund)
    alerts = evaluate_compliance_rules(db, fund=fund, risk_snapshot=risk)
    latest_run = db.scalar(
        select(ReconRun).where(ReconRun.fund_id == fund.id).order_by(ReconRun.created_at.desc())
    )
    open_breaks = db.scalar(
        select(func.count(ReconBreak.id)).where(
            ReconBreak.fund_id == fund.id,
            ReconBreak.status.in_(["OPEN", "PENDING_APPROVAL"]),
        )
    ) or 0
    pending_approvals = db.scalar(
        select(func.count(ReconBreak.id)).where(
            ReconBreak.fund_id == fund.id,
            ReconBreak.status == "PENDING_APPROVAL",
        )
    ) or 0
    resolved_breaks = db.scalar(
        select(func.count(ReconBreak.id)).where(
            ReconBreak.fund_id == fund.id,
            ReconBreak.status.in_(["RESOLVED", "WAIVED"]),
        )
    ) or 0
    total_break_notional = db.scalar(
        select(func.coalesce(func.sum(ReconBreak.notional_diff), 0)).where(
            ReconBreak.fund_id == fund.id,
            ReconBreak.status.in_(["OPEN", "PENDING_APPROVAL"]),
        )
    ) or 0
    total_trades = db.scalar(
        select(func.count(LedgerEntry.id)).where(
            LedgerEntry.fund_id == fund.id,
            LedgerEntry.entry_type == "TRADE",
        )
    ) or 0
    recent_audit = list(
        db.scalars(select(AuditEvent).order_by(AuditEvent.created_at.desc()).limit(6)).all()
    )

    by_type_rows = db.execute(
        select(ReconBreak.break_type, func.count(ReconBreak.id))
        .where(ReconBreak.fund_id == fund.id)
        .group_by(ReconBreak.break_type)
    ).all()
    break_breakdown = {row[0]: int(row[1]) for row in by_type_rows}

    return {
        "fund": FundResponse.model_validate(fund),
        "as_of_date": risk["as_of_date"],
        "nav": risk["nav"],
        "daily_pnl": risk["daily_pnl"],
        "cash_pct": risk["cash_pct"],
        "sharpe_ratio": risk["sharpe_ratio"],
        "var_95_hist_pct": risk["var_95_hist_pct"],
        "var_95_hist_usd": risk["var_95_hist_usd"],
        "total_trades": int(total_trades),
        "latest_match_rate_pct": float(latest_run.match_rate_pct) if latest_run else 0.0,
        "last_recon_duration_ms": latest_run.duration_ms if latest_run else 0,
        "open_breaks": int(open_breaks),
        "pending_approvals": int(pending_approvals),
        "resolved_breaks": int(resolved_breaks),
        "open_break_notional": round(float(total_break_notional), 2),
        "active_compliance_alerts": len(alerts),
        "break_breakdown": break_breakdown,
        "nav_series_preview": risk["nav_series"][-60:],
        "recent_audit": [
            {
                "id": ev.id,
                "event_type": ev.event_type,
                "summary": ev.summary,
                "actor_email": ev.actor_email,
                "actor_role": ev.actor_role,
                "created_at": ev.created_at.isoformat(),
            }
            for ev in recent_audit
        ],
        "top_alerts": [
            {
                "id": a.id,
                "subject": a.subject,
                "severity": a.severity,
                "policy_ref": a.policy_ref,
                "message": a.message,
            }
            for a in alerts[:5]
        ],
    }
