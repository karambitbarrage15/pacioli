from decimal import Decimal
from sqlalchemy import select

from app.models.ledger import Fund, LedgerEntry
from app.models.recon import AuditEvent, ReconBreak
from app.services.generator import generate_trade_feeds
from app.services.ingest_service import create_ingest_batch, process_trade_batch
from app.services.recon_engine import run_reconciliation
from tests.conftest import login_token


def test_maker_checker_workflow_and_balanced_adjustment(client, db_session):
    fund = db_session.scalar(select(Fund))
    ds = generate_trade_feeds(fund_code=fund.code, trade_count=200, seed=55, break_rate=0.15, malformed_count=0)
    b = create_ingest_batch(db_session, fund=fund, source_name="MC_TEST", total_records=0)
    process_trade_batch(db_session, batch_id=b.id, internal_rows=ds.internal_trades, custodian_rows=ds.custodian_trades)
    run_reconciliation(db_session, fund=fund, batch_id=b.id)

    breaks = list(db_session.scalars(select(ReconBreak).where(ReconBreak.break_type == "PRICE_BREAK")).all())
    assert len(breaks) >= 2
    brk1, brk2 = breaks[0], breaks[1]

    analyst_h = {"Authorization": f"Bearer {login_token(client, 'analyst@clearline.local')}"}
    manager_h = {"Authorization": f"Bearer {login_token(client, 'manager@clearline.local')}"}

    # 1. Analyst proposes adjustment on brk1
    prop = client.post(
        f"/api/v1/recon/breaks/{brk1.id}/propose",
        json={"action": "ACCEPT_CUSTODIAN", "rationale": "Confirmed execution price against broker blotter"},
        headers=analyst_h,
    )
    assert prop.status_code == 200, prop.text
    res_id = prop.json()["id"]

    # 2. Analyst cannot approve (403 role)
    assert client.post(f"/api/v1/recon/resolutions/{res_id}/approve", json={"comment": "try"}, headers=analyst_h).status_code == 403

    # 3. Manager proposes on brk2 and tries self-approval -> MUST be blocked (403)
    prop_mgr = client.post(
        f"/api/v1/recon/breaks/{brk2.id}/propose",
        json={"action": "WAIVE", "rationale": "De minimis rounding difference under review"},
        headers=manager_h,
    )
    assert prop_mgr.status_code == 200
    mgr_res_id = prop_mgr.json()["id"]
    self_app = client.post(f"/api/v1/recon/resolutions/{mgr_res_id}/approve", json={"comment": "self"}, headers=manager_h)
    assert self_app.status_code == 403
    assert "self" in self_app.json()["detail"].lower() or "maker" in self_app.json()["detail"].lower()

    # 4. Manager approves analyst's request -> creates balanced DEBIT + CREDIT adjustment entries
    app = client.post(f"/api/v1/recon/resolutions/{res_id}/approve", json={"comment": "Verified"}, headers=manager_h)
    assert app.status_code == 200, app.text
    adj_group = app.json()["adjustment_group_id"]
    assert adj_group is not None

    adj_rows = list(db_session.scalars(select(LedgerEntry).where(LedgerEntry.adjustment_group_id == adj_group)).all())
    assert len(adj_rows) == 2
    sides = {r.account_side: r.notional for r in adj_rows}
    assert set(sides.keys()) == {"DEBIT", "CREDIT"}
    assert sides["DEBIT"] == sides["CREDIT"] and sides["DEBIT"] > Decimal("0")

    # 5. Audit events recorded immutably
    audits = list(db_session.scalars(select(AuditEvent).where(AuditEvent.event_type == "RESOLUTION_APPROVED")).all())
    assert len(audits) == 1
