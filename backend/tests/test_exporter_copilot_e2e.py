import io
from openpyxl import load_workbook

from tests.conftest import login_token


def test_e2e_flow_exports_and_copilot(client):
    analyst_h = {"Authorization": f"Bearer {login_token(client, 'analyst@clearline.local')}"}

    # 1. Health
    health = client.get("/api/v1/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"

    # 2. Trigger ingestion
    ing = client.post("/api/v1/ingest/trigger", json={"fund_code": "FT-USCORE", "trade_count": 200, "seed": 42}, headers=analyst_h)
    assert ing.status_code == 200, ing.text
    batch_id = ing.json()["id"]
    assert ing.json()["status"] == "COMPLETED"

    # 3. Run reconciliation
    rec = client.post("/api/v1/recon/run", json={"fund_code": "FT-USCORE", "batch_id": batch_id}, headers=analyst_h)
    assert rec.status_code == 200, rec.text
    assert rec.json()["match_rate_pct"] is not None

    # 4. Overview & Risk endpoints
    ov = client.get("/api/v1/overview?fund_code=FT-USCORE", headers=analyst_h)
    assert ov.status_code == 200
    assert ov.json()["nav"] > 0

    risk = client.get("/api/v1/risk/FT-USCORE", headers=analyst_h)
    assert risk.status_code == 200
    assert len(risk.json()["nav_series"]) > 200

    # 5. Excel export contains live formulas & multiple sheets
    xlsx = client.get("/api/v1/reports/FT-USCORE/excel", headers=analyst_h)
    assert xlsx.status_code == 200
    wb = load_workbook(io.BytesIO(xlsx.content), data_only=False)
    assert set(wb.sheetnames) == {"Summary", "Open Breaks", "Holdings & Risk", "Compliance Breaches", "Audit Trail"}
    sum_values = [wb["Summary"].cell(r, 2).value for r in range(1, wb["Summary"].max_row + 1)]
    assert any(isinstance(v, str) and v.startswith("=SUM(") for v in sum_values)

    # 6. PDF export returns valid PDF header
    pdf = client.get("/api/v1/reports/FT-USCORE/pdf", headers=analyst_h)
    assert pdf.status_code == 200
    assert pdf.content[:4] == b"%PDF"

    # 7. Grounded Copilot uses tool calls + policy citations
    cp = client.post(
        "/api/v1/copilot/query",
        json={"fund_code": "FT-USCORE", "question": "Why did the fund breach concentration limits and what are open price breaks > $500?"},
        headers=analyst_h,
    )
    assert cp.status_code == 200
    body = cp.json()
    assert len(body["tool_calls"]) >= 2
    assert len(body["citations"]) >= 1

    # Out-of-scope question refuses to hallucinate
    oos = client.post(
        "/api/v1/copilot/query",
        json={"fund_code": "FT-USCORE", "question": "Who will win the World Cup next year?"},
        headers=analyst_h,
    )
    assert oos.status_code == 200
    assert oos.json()["tool_calls"] == []
