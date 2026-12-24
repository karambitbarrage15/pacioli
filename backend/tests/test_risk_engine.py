import numpy as np
from decimal import Decimal
from sqlalchemy import select

from app.models.ledger import Fund
from app.services.compliance_engine import evaluate_compliance_rules
from app.services.risk_engine import compute_risk_metrics_from_returns


def test_analytical_risk_metrics_known_series():
    # Deterministic alternating returns + constant benchmark
    rets = np.array([0.02, -0.01, 0.015, -0.005, 0.01, -0.02, 0.005, 0.01, -0.015, 0.02])
    bench = np.array([0.01, -0.005, 0.0075, -0.0025, 0.005, -0.01, 0.0025, 0.005, -0.0075, 0.01])

    m1 = compute_risk_metrics_from_returns(rets, bench, risk_free_annual=0.0, mc_simulations=10000, seed=42)
    m2 = compute_risk_metrics_from_returns(rets, bench, risk_free_annual=0.0, mc_simulations=10000, seed=42)

    # Exact beta = 2.0 because portfolio return is literally 2x benchmark return
    assert abs(m1["beta"] - 2.0) < 1e-4

    # Volatility matches numpy sample std * sqrt(252)
    expected_vol = float(np.std(rets, ddof=1) * np.sqrt(252.0) * 100.0)
    assert abs(m1["annualized_volatility_pct"] - expected_vol) < 1e-3

    # Exact Historical VaR 95% matches -percentile(5)
    expected_var95 = float(max(-np.percentile(rets, 5.0), 0.0) * 100.0)
    assert abs(m1["var_95_hist_pct"] - expected_var95) < 1e-3

    # Deterministic MC seed reproducibility
    assert m1["var_95_mc_pct"] == m2["var_95_mc_pct"]
    assert m1["max_drawdown_pct"] > 0.0


def test_compliance_rules_detect_breaches(db_session):
    fund = db_session.scalar(select(Fund))
    fake_snapshot = {
        "as_of_date": "2026-12-23",
        "cash_pct": 1.25,  # breaches MIN_CASH 2%
        "holdings": [
            {"symbol": "NVDA", "weight_pct": Decimal("18.50")},  # breaches MAX_POSITION 10%
            {"symbol": "JPM", "weight_pct": Decimal("7.00")},
        ],
        "sector_exposure": {
            "Technology": 36.4,  # breaches MAX_SECTOR 30%
            "Financials": 14.0,
        },
    }
    alerts = evaluate_compliance_rules(db_session, fund=fund, risk_snapshot=fake_snapshot)
    subjects = {a.subject for a in alerts}
    assert {"NVDA", "Technology", "CASH"}.issubset(subjects)
    assert len(alerts) == 3
