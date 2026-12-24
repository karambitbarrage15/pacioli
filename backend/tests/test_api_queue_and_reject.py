from sqlalchemy import select

from app.models.ledger import Fund
from app.models.recon import ReconBreak
from tests.conftest import login_token


def test_recon_queue_filters_reject_and_batch_endpoints(client, db_session):
    analyst_h = {"Authorization": f"Bearer {login_token(client, 'analyst@clearline.local')}"}
    manager_h = {"Authorization": f"Bearer {login_token(client, 'manager@clearline.local')}"}

    # Demo accounts
    demos = client.get("/api/v1/auth/demo-accounts")
    assert demos.status_code == 200
    assert len(demos.json()) == 3

    # Trigger ingest + recon
    ing = client.post(
        "/api/v1/ingest/trigger",
        json={"fund_code": "FT-USCORE", "trade_count": 200, "seed": 21},
        headers=analyst_h,
    )
    assert ing.status_code == 200
    batch_id = ing.json()["id"]

    # Batch list, detail, and rejected dead-letter rows
    assert client.get("/api/v1/ingest/batches", headers=analyst_h).status_code == 200
    assert client.get(f"/api/v1/ingest/batches/{batch_id}", headers=analyst_h).status_code == 200
    rej = client.get(f"/api/v1/ingest/batches/{batch_id}/rejected", headers=analyst_h)
    assert rej.status_code == 200
    assert len(rej.json()) == 4

    # Recon run & runs list
    run = client.post(
        "/api/v1/recon/run",
        json={"fund_code": "FT-USCORE", "batch_id": batch_id},
        headers=analyst_h,
    )
    assert run.status_code == 200
    runs = client.get("/api/v1/recon/runs?fund_code=FT-USCORE", headers=analyst_h)
    assert runs.status_code == 200
    assert len(runs.json()) >= 1

    # Filtered queue query
    q = client.get(
        "/api/v1/recon/breaks?fund_code=FT-USCORE&status=OPEN&page=1&page_size=10",
        headers=analyst_h,
    )
    assert q.status_code == 200
    data = q.json()
    assert data["total"] > 0
    assert len(data["items"]) <= 10

    # Propose as analyst, then reject as manager -> break reopens to OPEN
    brk_id = data["items"][0]["id"]
    prop = client.post(
        f"/api/v1/recon/breaks/{brk_id}/propose",
        json={"action": "WAIVE", "rationale": "Initial proposal to be rejected by checker"},
        headers=analyst_h,
    )
    assert prop.status_code == 200
    res_id = prop.json()["id"]

    # Verify queue shows PENDING_APPROVAL metadata
    q_pend = client.get(
        "/api/v1/recon/breaks?fund_code=FT-USCORE&status=PENDING_APPROVAL",
        headers=analyst_h,
    )
    assert q_pend.status_code == 200
    assert q_pend.json()["items"][0]["pending_resolution_id"] == res_id

    # Manager rejects -> reopens break
    rej_res = client.post(
        f"/api/v1/recon/resolutions/{res_id}/reject",
        json={"comment": "Needs broker confirm PDF"},
        headers=manager_h,
    )
    assert rej_res.status_code == 200
    assert rej_res.json()["status"] == "REJECTED"

    db_session.expire_all()
    brk = db_session.get(ReconBreak, brk_id)
    assert brk.status == "OPEN"
    assert db_session.scalar(select(Fund)).code == "FT-USCORE"
