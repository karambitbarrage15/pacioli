# Clearline — Portfolio Risk, Trade Reconciliation & Compliance Engine

> Institutional asset-management operations platform featuring **idempotent trade ingestion**, a **3-pass `Decimal` reconciliation engine**, **database-enforced immutable double-entry ledger & audit trail**, **maker-checker RBAC controls**, **analytical VaR/Sharpe/Beta risk engine**, **IPS-2026 compliance monitoring**, **styled Excel & PDF report exports**, and a **grounded Policy Copilot**.

![CI](https://img.shields.io/badge/tests-13%20passed%20%7C%2090%25%20cov-0D9488) ![Bench](https://img.shields.io/badge/100K%20recon-4.69s%20(21.3K%2Fs)-0B2545) ![Accuracy](https://img.shields.io/badge/break%20F1-1.000%20(3%2C928%2F3%2C928)-1D4E89)

---

## Verified 100K-Trade Benchmark (`docs/benchmarks.json`)

Measured locally via `python backend/scripts/benchmark.py --trades 100000 --seed 42`:

| Metric | Measured Result |
| :--- | :--- |
| Trade pairs generated | **100,000** (`199,392` valid rows + `10` malformed rows) |
| Ingestion throughput | **13.62 s** (**14,643 rows/sec**) via SQLAlchemy Core chunked inserts |
| Reconciliation throughput | **4.69 s** (**21,346 trade-pairs/sec**) via lightweight row-tuple engine |
| Break classification | **3,928 / 3,928 TP · 0 FP · 0 FN** (**Precision `1.00`, Recall `1.00`, F1 `1.00`**) |
| Malformed rows routed to DLQ | **10 / 10** captured in `rejected_rows` without aborting valid trades |

> **Engineering optimization note:** Replacing ORM `lazy="joined"` loads (`identity_map` overhead at 200K rows) with lightweight SQLAlchemy column-tuple selects and Core chunked inserts eliminated a `MemoryError` and brought 100K-pair reconciliation down to **4.69 s**.

---

## Key Capabilities

- **Exact `Decimal` Reconciliation Engine:** Matches internal fund ledger vs. custodian statements using `NUMERIC(20, 6)` precision across 3 deterministic passes (`PRICE_BREAK`, `QTY_BREAK`, `DUPLICATE`, `MISSING_IN_CUSTODIAN`, `MISSING_IN_INTERNAL`, `SETTLEMENT_DELAY`) with basis-point tolerance and idempotent break fingerprints.
- **Database-Enforced Immutability:** Triggers block `UPDATE` and `DELETE` on `ledger_entries` and `audit_events` on both **PostgreSQL 16** (`BEFORE UPDATE OR DELETE`) and **SQLite** (`RAISE(ABORT, ...)`).
- **Maker-Checker RBAC Controls:** `ANALYST` proposes break resolutions; `MANAGER` approves/rejects; `AUDITOR` has read-only access. Self-approval (`maker_id == checker_id`) is rejected with `403 Forbidden`. Approved ledger adjustments post a balanced `DEBIT`/`CREDIT` pair inside one atomic transaction.
- **Quantitative Portfolio Risk & IPS Compliance:** Computes daily **NAV**, **P&L**, **Annualized Volatility**, **Sharpe Ratio**, **Beta vs. SPY**, **Max Drawdown**, and **95%/99% VaR (Historical & Monte Carlo, 10K paths)** using `NumPy`/`Pandas`/`SciPy`, plus automated concentration (`10%`), sector (`30%`), and cash buffer (`2%`) breach alerts.
- **Executive Excel & PDF Exports:** Streams a formatted 5-sheet `.xlsx` workbook (with live Excel `SUM`/`AVERAGE`/`COUNTA` formulas, frozen headers, and auto-filters via `openpyxl`) and a styled executive PDF report (`reportlab`). Every export writes an immutable audit event.
- **Grounded Policy Copilot:** Answers natural-language analyst queries by routing every metric to typed read-only SQL/service tools and citing clauses from [`docs/fund_policy.md`](docs/fund_policy.md) — zero LLM arithmetic.
- **Pluggable Async Broker:** Supports `inprocess` (zero-config local dev), `celery` + **Redis** (default Docker Compose), and optional **Apache Kafka** (KRaft profile).

---

## Quick Start

### Option A: Docker Compose (PostgreSQL 16 + Redis + Celery + FastAPI + Next.js)
```bash
cp .env.example .env
docker compose up --build
```
- **Frontend:** http://localhost:3000  
- **FastAPI Docs:** http://localhost:8000/docs  
- *(Optional Kafka KRaft profile: `docker compose --profile kafka up --build`)*

### Option B: Local Zero-Docker Run (SQLite + In-Process Broker)
```bash
# Backend
cd backend
python -m venv .venv && .venv\Scripts\activate  # (or source .venv/bin/activate)
pip install -r requirements.txt
alembic upgrade head
python -m app.services.seed
uvicorn app.main:app --reload --port 8000

# Frontend (new terminal)
cd frontend
npm install
npm run dev
```

### Demo Accounts (`DEMO_MODE=true`)
| Role | Email | Password | Permissions |
| :--- | :--- | :--- | :--- |
| **ANALYST** | `analyst@clearline.local` | `Clearline123!` | Ingest, run recon, propose break fixes |
| **MANAGER** | `manager@clearline.local` | `Clearline123!` | Propose & approve/reject others' proposals |
| **AUDITOR** | `auditor@clearline.local` | `Clearline123!` | Read-only queue, risk, exports & audit trail |

---

## Testing & Verification

```bash
cd backend
pytest --cov=app --cov-report=term-missing
python scripts/benchmark.py --trades 100000 --seed 42 --out ../docs/benchmarks.json

cd ../frontend
npm run build
```

See [`docs/architecture.md`](docs/architecture.md) for the full system diagram and [`docs/fund_policy.md`](docs/fund_policy.md) for the IPS-2026 compliance policy clauses.
