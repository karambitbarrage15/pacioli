from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.ledger import Fund
from app.models.recon import ComplianceAlert, ComplianceRule

Q4 = Decimal("0.0001")


def evaluate_compliance_rules(
    db: Session,
    *,
    fund: Fund,
    risk_snapshot: dict[str, Any],
) -> list[ComplianceAlert]:
    """
    Evaluate active compliance rules against a computed fund risk snapshot.
    Idempotent per (fund_id, rule_id, as_of_date, subject).
    """
    rules = list(
        db.scalars(
            select(ComplianceRule).where(ComplianceRule.fund_id == fund.id, ComplianceRule.is_active == True)  # noqa: E712
        ).all()
    )
    as_of_date = str(risk_snapshot["as_of_date"])
    existing_map = {
        (a.rule_id, a.subject): a
        for a in db.scalars(
            select(ComplianceAlert).where(
                ComplianceAlert.fund_id == fund.id,
                ComplianceAlert.as_of_date == as_of_date,
            )
        ).all()
    }

    alerts_out: list[ComplianceAlert] = []
    breaches: list[tuple[ComplianceRule, str, Decimal, str]] = []

    for rule in rules:
        thresh = Decimal(rule.threshold_pct).quantize(Q4)
        if rule.rule_type == "MAX_POSITION":
            for h in risk_snapshot["holdings"]:
                actual = Decimal(str(h["weight_pct"])).quantize(Q4)
                if actual > thresh:
                    delta = (actual - thresh).quantize(Q4, rounding=ROUND_HALF_UP)
                    breaches.append(
                        (
                            rule,
                            h["symbol"],
                            actual,
                            f"Position {h['symbol']} at {actual:.2f}% exceeds {thresh:.2f}% single-issuer limit (+{delta:.2f}%)",
                        )
                    )
        elif rule.rule_type == "MAX_SECTOR":
            for sector, pct in risk_snapshot["sector_exposure"].items():
                actual = Decimal(str(pct)).quantize(Q4)
                if actual > thresh:
                    delta = (actual - thresh).quantize(Q4, rounding=ROUND_HALF_UP)
                    breaches.append(
                        (
                            rule,
                            sector,
                            actual,
                            f"Sector '{sector}' exposure at {actual:.2f}% exceeds {thresh:.2f}% cap (+{delta:.2f}%)",
                        )
                    )
        elif rule.rule_type == "MIN_CASH":
            actual = Decimal(str(risk_snapshot["cash_pct"])).quantize(Q4)
            if actual < thresh:
                delta = (actual - thresh).quantize(Q4, rounding=ROUND_HALF_UP)
                breaches.append(
                    (
                        rule,
                        "CASH",
                        actual,
                        f"Cash liquidity buffer at {actual:.2f}% is below {thresh:.2f}% minimum ({delta:.2f}%)",
                    )
                )

    for rule, subject, actual, msg in breaches:
        key = (rule.id, subject)
        thresh = Decimal(rule.threshold_pct).quantize(Q4)
        delta = (actual - thresh).quantize(Q4, rounding=ROUND_HALF_UP)
        if key in existing_map:
            alert = existing_map[key]
            alert.actual_pct = actual
            alert.delta_pct = delta
            alert.message = msg
            alerts_out.append(alert)
        else:
            alert = ComplianceAlert(
                fund_id=fund.id,
                rule_id=rule.id,
                as_of_date=as_of_date,
                subject=subject,
                actual_pct=actual,
                threshold_pct=thresh,
                delta_pct=delta,
                severity=rule.severity,
                status="OPEN",
                message=msg,
                policy_ref=rule.policy_ref,
            )
            db.add(alert)
            alerts_out.append(alert)

    db.commit()
    for a in alerts_out:
        db.refresh(a)
    return alerts_out
