# Clearline Architecture

```mermaid
flowchart LR
    subgraph Feeds["Trade & Market Feeds"]
        INT["Internal Fund Ledger"]
        CUST["Custodian Statement"]
        MKT["Cached Market Prices CSV"]
    end

    subgraph Async["Broker Layer (Pluggable)"]
        BRK["In-Process / Celery+Redis / Kafka (KRaft)"]
    end

    subgraph API["FastAPI Backend"]
        ING["Idempotent Ingest Service"]
        REC["3-Pass Decimal Recon Engine"]
        MC["Maker-Checker RBAC Controls"]
        RISK["Quant Risk & VaR Engine"]
        COMP["IPS-2026 Compliance Engine"]
        EXP["Excel (.xlsx) & PDF Exporters"]
        COP["Grounded SQL/Policy Copilot"]
    end

    subgraph DB["PostgreSQL 16 (SQLite Local Dev)"]
        LEDGER["ledger_entries (IMMUTABLE trigger)"]
        AUDIT["audit_events (IMMUTABLE trigger)"]
        RECON["recon_breaks & resolution_requests"]
        DLQ["rejected_rows (dead-letter log)"]
    end

    UI["Next.js 15 + Tailwind + Recharts UI"]

    INT --> BRK
    CUST --> BRK
    BRK --> ING
    ING --> LEDGER
    ING --> DLQ
    LEDGER --> REC
    REC --> RECON
    RECON --> MC
    MC --> LEDGER
    MC --> AUDIT
    LEDGER --> RISK
    MKT --> RISK
    RISK --> COMP
    COMP --> EXP
    RECON --> EXP
    AUDIT --> EXP
    RECON --> COP
    RISK --> COP
    UI <--> API
```

## Key Engineering Controls

1. **Exact Decimal Precision:** All monetary columns use `NUMERIC(20, 6)` and reconciliation math runs in Python `Decimal` — eliminating binary floating-point rounding breaks.
2. **Database-Enforced Immutability:** Both `ledger_entries` and `audit_events` install triggers blocking `UPDATE` and `DELETE` on PostgreSQL (`BEFORE UPDATE OR DELETE`) and SQLite (`RAISE(ABORT, ...)`).
3. **Double-Entry Compensating Adjustments:** Approving `ADJUST_LEDGER` or `ACCEPT_CUSTODIAN` inserts a balanced `DEBIT`/`CREDIT` pair inside one atomic transaction linked by `adjustment_group_id`.
4. **Segregation of Duties (Maker-Checker):** Analysts propose resolutions (`OPEN -> PENDING_APPROVAL`); Managers approve/reject, and self-approval (`maker_id == checker_id`) is hard-blocked with `403 Forbidden`.
5. **Zero-Hallucination Analytics & Copilot:** Risk metrics (`Volatility`, `Sharpe`, `Beta`, `Max Drawdown`, `Historical & Monte Carlo VaR`) run deterministically in NumPy/SciPy, and the Policy Copilot delegates every number to typed read-only SQL/service functions while citing `docs/fund_policy.md`.
