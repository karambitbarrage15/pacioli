from tests.conftest import login_token


def test_auth_login_and_me(client):
    bad = client.post("/api/v1/auth/login", json={"email": "analyst@clearline.local", "password": "wrong"})
    assert bad.status_code == 401

    token = login_token(client, "analyst@clearline.local")
    me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["role"] == "ANALYST"


def test_rbac_blocks_auditor_from_mutating_endpoints(client):
    unauth = client.get("/api/v1/funds")
    assert unauth.status_code == 401

    auditor_token = login_token(client, "auditor@clearline.local")
    headers = {"Authorization": f"Bearer {auditor_token}"}

    # Auditor can read funds and audit log
    assert client.get("/api/v1/funds", headers=headers).status_code == 200
    assert client.get("/api/v1/audit", headers=headers).status_code == 200

    # Auditor cannot trigger ingestion or recon
    resp = client.post("/api/v1/ingest/trigger", json={"fund_code": "FT-USCORE", "trade_count": 50}, headers=headers)
    assert resp.status_code == 403

    resp2 = client.post("/api/v1/recon/run", json={"fund_code": "FT-USCORE"}, headers=headers)
    assert resp2.status_code == 403
