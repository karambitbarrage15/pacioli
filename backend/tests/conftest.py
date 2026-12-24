from __future__ import annotations

from decimal import Decimal
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

import app.core.db as db_module
from app.core.security import Role, hash_password
from app.models.ledger import Fund, Security, User
from app.models.recon import ComplianceRule
from app.services.market_data import SECURITY_UNIVERSE, generate_market_prices_csv, PRICES_CSV


@pytest.fixture(scope="session", autouse=True)
def ensure_prices_fixture():
    if not PRICES_CSV.exists():
        generate_market_prices_csv()


@pytest.fixture()
def test_db_url(tmp_path: Path) -> str:
    return f"sqlite:///{(tmp_path / 'test_clearline.db').as_posix()}"


@pytest.fixture()
def db_session(test_db_url: str):
    eng = db_module.reconfigure_database(test_db_url)
    db_module.init_db(eng)
    session: Session = db_module.SessionLocal()
    try:
        # Seed minimal deterministic users, securities, fund, and rules
        analyst = User(email="analyst@clearline.local", full_name="Test Analyst", password_hash=hash_password("Pass123!"), role=Role.ANALYST.value)
        manager = User(email="manager@clearline.local", full_name="Test Manager", password_hash=hash_password("Pass123!"), role=Role.MANAGER.value)
        auditor = User(email="auditor@clearline.local", full_name="Test Auditor", password_hash=hash_password("Pass123!"), role=Role.AUDITOR.value)
        session.add_all([analyst, manager, auditor])

        for s in SECURITY_UNIVERSE:
            session.add(
                Security(
                    symbol=s["symbol"],
                    isin=s["isin"],
                    name=s["name"],
                    asset_class=s["asset_class"],
                    sector=s["sector"],
                    currency="USD",
                    is_benchmark=s["is_benchmark"],
                )
            )
        fund = Fund(
            code="FT-USCORE",
            name="US Core Equity Growth Fund",
            base_currency="USD",
            benchmark_symbol="SPY",
            inception_cash=Decimal("25000000.000000"),
            strategy="Large-Cap Core Equity",
        )
        session.add(fund)
        session.flush()
        session.add_all([
            ComplianceRule(fund_id=fund.id, rule_code="MAX_POS_10", name="Single Issuer", rule_type="MAX_POSITION", threshold_pct=Decimal("10.0"), severity="HIGH", policy_ref="IPS-2026-SEC-1"),
            ComplianceRule(fund_id=fund.id, rule_code="MAX_SEC_30", name="Sector Cap", rule_type="MAX_SECTOR", threshold_pct=Decimal("30.0"), severity="MEDIUM", policy_ref="IPS-2026-SEC-2"),
            ComplianceRule(fund_id=fund.id, rule_code="MIN_CASH_2", name="Min Cash", rule_type="MIN_CASH", threshold_pct=Decimal("2.0"), severity="CRITICAL", policy_ref="IPS-2026-SEC-3"),
        ])
        session.commit()
        yield session
    finally:
        session.close()


@pytest.fixture()
def client(db_session: Session):
    from app.main import app

    def _override_get_db():
        s = db_module.SessionLocal()
        try:
            yield s
        finally:
            s.close()

    app.dependency_overrides[db_module.get_db] = _override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def login_token(client: TestClient, email: str, password: str = "Pass123!") -> str:
    resp = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, resp.text
    return resp.json()["access_token"]
