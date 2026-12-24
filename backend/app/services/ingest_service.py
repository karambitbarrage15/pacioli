from __future__ import annotations

import json
import uuid
from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.ledger import (
    CustodianTrade,
    Fund,
    IngestBatch,
    LedgerEntry,
    RejectedRow,
    Security,
)
from app.services.audit import log_audit_event

Q6 = Decimal("0.000001")


def _parse_decimal(raw: Any, field: str) -> Decimal:
    try:
        val = Decimal(str(raw)).quantize(Q6, rounding=ROUND_HALF_UP)
    except (InvalidOperation, TypeError, ValueError) as exc:
        raise ValueError(f"Invalid decimal for '{field}': {raw!r}") from exc
    if val <= 0:
        raise ValueError(f"Field '{field}' must be > 0, got {val}")
    return val


def _parse_date(raw: Any, field: str) -> date:
    try:
        return date.fromisoformat(str(raw))
    except (TypeError, ValueError) as exc:
        raise ValueError(f"Invalid ISO date for '{field}': {raw!r}") from exc


def create_ingest_batch(
    db: Session,
    *,
    fund: Fund,
    source_name: str,
    total_records: int,
    broker_backend: str | None = None,
    actor=None,
) -> IngestBatch:
    settings = get_settings()
    batch = IngestBatch(
        id=f"BATCH-{uuid.uuid4().hex[:12].upper()}",
        fund_id=fund.id,
        source_name=source_name,
        broker_backend=broker_backend or settings.broker_backend,
        status="PENDING",
        total_records=total_records,
        created_by=getattr(actor, "id", None) if actor else None,
    )
    db.add(batch)
    db.commit()
    db.refresh(batch)
    return batch


def process_trade_batch(
    db: Session,
    *,
    batch_id: str,
    internal_rows: list[dict[str, Any]],
    custodian_rows: list[dict[str, Any]],
    actor=None,
    chunk_size: int = 2000,
) -> IngestBatch:
    """
    Idempotently ingest internal ledger rows and custodian statement rows into PostgreSQL/SQLite.
    Malformed rows are recorded in rejected_rows (dead-letter log) without aborting valid trades.
    """
    batch = db.get(IngestBatch, batch_id)
    if not batch:
        raise ValueError(f"Batch '{batch_id}' not found")

    batch.status = "PROCESSING"
    batch.total_records = len(internal_rows) + len(custodian_rows)
    db.commit()

    try:
        sec_map = {s.symbol: s.id for s in db.scalars(select(Security)).all()}
        existing_ledger_keys = set(
            db.execute(
                select(LedgerEntry.external_trade_id, LedgerEntry.account_side, LedgerEntry.entry_type)
            ).all()
        )
        existing_cust_keys = set(
            db.execute(select(CustodianTrade.source, CustodianTrade.custodian_ref)).all()
        )

        processed = 0
        skipped = 0
        rejected = 0

        ledger_mappings: list[dict[str, Any]] = []
        rejected_mappings: list[dict[str, Any]] = []

        for row in internal_rows:
            try:
                ext_id = str(row["external_trade_id"]).strip()
                symbol = str(row["symbol"]).strip().upper()
                side = str(row["trade_side"]).strip().upper()
                if not ext_id:
                    raise ValueError("Missing external_trade_id")
                if symbol not in sec_map:
                    raise ValueError(f"Unknown security symbol '{symbol}'")
                if side not in ("BUY", "SELL"):
                    raise ValueError(f"Invalid trade_side '{side}'")
                qty = _parse_decimal(row["quantity"], "quantity")
                price = _parse_decimal(row["price"], "price")
                t_date = _parse_date(row["trade_date"], "trade_date")
                s_date = _parse_date(row["settle_date"], "settle_date")
                notional = (qty * price).quantize(Q6, rounding=ROUND_HALF_UP)

                account_side = "DEBIT" if side == "BUY" else "CREDIT"
                key = (ext_id, account_side, "TRADE")
                if key in existing_ledger_keys:
                    skipped += 1
                    continue
                existing_ledger_keys.add(key)

                ledger_mappings.append(
                    {
                        "batch_id": batch.id,
                        "fund_id": batch.fund_id,
                        "security_id": sec_map[symbol],
                        "external_trade_id": ext_id,
                        "entry_type": "TRADE",
                        "account_side": account_side,
                        "account_name": "PORTFOLIO_SECURITIES",
                        "trade_side": side,
                        "quantity": qty,
                        "price": price,
                        "notional": notional,
                        "currency": str(row.get("currency", "USD")).upper(),
                        "trade_date": t_date,
                        "settle_date": s_date,
                        "counterparty": str(row.get("counterparty", "PRIME_BROKER")),
                    }
                )
                processed += 1
            except Exception as exc:
                rejected += 1
                rejected_mappings.append(
                    {
                        "batch_id": batch.id,
                        "source": "INTERNAL",
                        "raw_payload": json.dumps(row, default=str)[:2000],
                        "reason": str(exc)[:255],
                    }
                )

        cust_mappings: list[dict[str, Any]] = []
        for row in custodian_rows:
            try:
                ext_id = str(row["external_trade_id"]).strip()
                source = str(row.get("source", "CUSTODIAN_A")).strip().upper()
                cust_ref = str(row.get("custodian_ref", ext_id)).strip()
                symbol = str(row["symbol"]).strip().upper()
                side = str(row["trade_side"]).strip().upper()
                if not ext_id or not cust_ref:
                    raise ValueError("Missing external_trade_id or custodian_ref")
                if symbol not in sec_map:
                    raise ValueError(f"Unknown security symbol '{symbol}'")
                if side not in ("BUY", "SELL"):
                    raise ValueError(f"Invalid trade_side '{side}'")
                qty = _parse_decimal(row["quantity"], "quantity")
                price = _parse_decimal(row["price"], "price")
                t_date = _parse_date(row["trade_date"], "trade_date")
                s_date = _parse_date(row["settle_date"], "settle_date")
                notional = (qty * price).quantize(Q6, rounding=ROUND_HALF_UP)

                key = (source, cust_ref)
                if key in existing_cust_keys:
                    skipped += 1
                    continue
                existing_cust_keys.add(key)

                cust_mappings.append(
                    {
                        "batch_id": batch.id,
                        "fund_id": batch.fund_id,
                        "security_id": sec_map[symbol],
                        "source": source,
                        "external_trade_id": ext_id,
                        "trade_side": side,
                        "quantity": qty,
                        "price": price,
                        "notional": notional,
                        "currency": str(row.get("currency", "USD")).upper(),
                        "trade_date": t_date,
                        "settle_date": s_date,
                        "custodian_ref": cust_ref,
                    }
                )
                processed += 1
            except Exception as exc:
                rejected += 1
                rejected_mappings.append(
                    {
                        "batch_id": batch.id,
                        "source": "CUSTODIAN",
                        "raw_payload": json.dumps(row, default=str)[:2000],
                        "reason": str(exc)[:255],
                    }
                )

        # Chunked Core inserts bypass ORM unit-of-work identity-map overhead at 100K+ scale
        for i in range(0, len(ledger_mappings), chunk_size):
            db.execute(LedgerEntry.__table__.insert(), ledger_mappings[i : i + chunk_size])
        for i in range(0, len(cust_mappings), chunk_size):
            db.execute(CustodianTrade.__table__.insert(), cust_mappings[i : i + chunk_size])
        for i in range(0, len(rejected_mappings), chunk_size):
            db.execute(RejectedRow.__table__.insert(), rejected_mappings[i : i + chunk_size])

        batch.processed_records = processed
        batch.skipped_duplicates = skipped
        batch.rejected_records = rejected
        batch.status = "COMPLETED"
        batch.completed_at = datetime.now(timezone.utc)

        log_audit_event(
            db,
            event_type="INGEST_COMPLETED",
            entity_type="INGEST_BATCH",
            entity_id=batch.id,
            actor=actor,
            summary=f"Ingested {processed} records ({skipped} skipped dupes, {rejected} rejected)",
            payload={
                "source": batch.source_name,
                "broker": batch.broker_backend,
                "processed": processed,
                "skipped_duplicates": skipped,
                "rejected": rejected,
            },
        )
        db.commit()
        db.refresh(batch)
        return batch
    except Exception as exc:
        db.rollback()
        batch = db.get(IngestBatch, batch_id)
        if batch:
            batch.status = "FAILED"
            batch.error_message = str(exc)[:1000]
            batch.completed_at = datetime.now(timezone.utc)
            db.commit()
            db.refresh(batch)
        raise
