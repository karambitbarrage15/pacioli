from __future__ import annotations

from decimal import Decimal

from sqlalchemy import func, select

from app.core.db import SessionLocal, init_db
from app.core.security import Role, hash_password
from app.models.ledger import Fund, LedgerEntry, Security, User
from app.models.recon import ComplianceRule
from app.services.compliance_engine import evaluate_compliance_rules
from app.services.generator import generate_trade_feeds
from app.services.ingest_service import create_ingest_batch, process_trade_batch
from app.services.market_data import SECURITY_UNIVERSE, generate_market_prices_csv, PRICES_CSV
from app.services.recon_engine import run_reconciliation
from app.services.risk_engine import compute_fund_risk_snapshot

DEMO_USERS = [
    ("analyst@clearline.local", "Ananya Rao", "Clearline123!", Role.ANALYST.value),
    ("manager@clearline.local", "Vikram Menon", "Clearline123!", Role.MANAGER.value),
    ("auditor@clearline.local", "Meera Nair", "Clearline123!", Role.AUDITOR.value),
]

DEMO_FUNDS = [
    {
        "code": "FT-USCORE",
        "name": "US Core Equity Growth Fund",
        "base_currency": "USD",
        "benchmark_symbol": "SPY",
        "inception_cash": Decimal("25000000.000000"),
        "strategy": "Large-Cap Core Equity",
    },
    {
        "code": "FT-INCOME",
        "name": "Global Balanced Income Fund",
        "base_currency": "USD",
        "benchmark_symbol": "SPY",
        "inception_cash": Decimal("18000000.000000"),
        "strategy": "Multi-Asset Income & Core Bonds",
    },
]


def seed_database(load_demo_trades: bool = True, trades_per_fund: int = 800) -> None:
    """Idempotently initialize schema, triggers, market fixtures, users, funds, rules, and demo data."""
    init_db()
    if not PRICES_CSV.exists():
        generate_market_prices_csv()

    db = SessionLocal()
    try:
        # 1. Users
        for email, full_name, pwd, role in DEMO_USERS:
            if not db.scalar(select(User).where(User.email == email)):
                db.add(User(email=email, full_name=full_name, password_hash=hash_password(pwd), role=role))
        db.commit()

        # 2. Securities
        for sec in SECURITY_UNIVERSE:
            if not db.scalar(select(Security).where(Security.symbol == sec["symbol"])):
                db.add(
                    Security(
                        symbol=sec["symbol"],
                        isin=sec["isin"],
                        name=sec["name"],
                        asset_class=sec["asset_class"],
                        sector=sec["sector"],
                        currency="USD",
                        is_benchmark=sec["is_benchmark"],
                    )
                )
        db.commit()

        # 3. Funds & Compliance Rules
        funds: list[Fund] = []
        for fmeta in DEMO_FUNDS:
            fund = db.scalar(select(Fund).where(Fund.code == fmeta["code"]))
            if not fund:
                fund = Fund(**fmeta)
                db.add(fund)
                db.commit()
                db.refresh(fund)
            funds.append(fund)

            default_rules = [
                ("MAX_POS_10", "Single-Issuer Concentration Limit", "MAX_POSITION", Decimal("10.0000"), "HIGH", "IPS-2026-SEC-1"),
                ("MAX_SEC_30", "Single-Sector Exposure Cap", "MAX_SECTOR", Decimal("30.0000"), "MEDIUM", "IPS-2026-SEC-2"),
                ("MIN_CASH_2", "Minimum Cash Liquidity Buffer", "MIN_CASH", Decimal("2.0000"), "CRITICAL", "IPS-2026-SEC-3"),
            ]
            for rcode, rname, rtype, thresh, sev, pref in default_rules:
                exists = db.scalar(
                    select(ComplianceRule).where(
                        ComplianceRule.fund_id == fund.id,
                        ComplianceRule.rule_code == rcode,
                    )
                )
                if not exists:
                    db.add(
                        ComplianceRule(
                            fund_id=fund.id,
                            rule_code=rcode,
                            name=rname,
                            rule_type=rtype,
                            threshold_pct=thresh,
                            severity=sev,
                            policy_ref=pref,
                            is_active=True,
                        )
                    )
            db.commit()

        # 4. Demo trade feeds, recon run, and compliance evaluation (only if empty)
        if load_demo_trades:
            analyst = db.scalar(select(User).where(User.email == "analyst@clearline.local"))
            for idx, fund in enumerate(funds):
                existing_cnt = db.scalar(select(func.count(LedgerEntry.id)).where(LedgerEntry.fund_id == fund.id))
                if existing_cnt and existing_cnt > 0:
                    continue
                ds = generate_trade_feeds(
                    fund_code=fund.code,
                    trade_count=trades_per_fund,
                    seed=42 + idx * 7,
                    break_rate=0.065,
                    malformed_count=4,
                    id_prefix="TRD",
                )
                batch = create_ingest_batch(
                    db,
                    fund=fund,
                    source_name="SEED_CUSTODIAN_FEED",
                    total_records=len(ds.internal_trades) + len(ds.custodian_trades),
                    broker_backend="inprocess",
                    actor=analyst,
                )
                process_trade_batch(
                    db,
                    batch_id=batch.id,
                    internal_rows=ds.internal_trades,
                    custodian_rows=ds.custodian_trades,
                    actor=analyst,
                )
                run_reconciliation(db, fund=fund, batch_id=batch.id, actor=analyst)
                risk = compute_fund_risk_snapshot(db, fund)
                evaluate_compliance_rules(db, fund=fund, risk_snapshot=risk)

        print("Clearline database seeded successfully.")
    finally:
        db.close()


if __name__ == "__main__":
    seed_database()
