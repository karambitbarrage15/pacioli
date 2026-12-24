from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError

from app.models.ledger import Fund, LedgerEntry, Security
from app.models.recon import AuditEvent


def test_ledger_entries_immutable_trigger(db_session):
    fund = db_session.scalar(select(Fund))
    sec = db_session.scalar(select(Security).where(Security.symbol == "AAPL"))
    entry = LedgerEntry(
        fund_id=fund.id,
        security_id=sec.id,
        external_trade_id="IMM-001",
        entry_type="TRADE",
        account_side="DEBIT",
        trade_side="BUY",
        quantity=Decimal("10.000000"),
        price=Decimal("200.000000"),
        notional=Decimal("2000.000000"),
        trade_date=date(2026, 12, 1),
        settle_date=date(2026, 12, 2),
    )
    db_session.add(entry)
    db_session.commit()

    with pytest.raises(IntegrityError, match="immutable"):
        db_session.execute(text("UPDATE ledger_entries SET price = 1.0 WHERE id = :id"), {"id": entry.id})
        db_session.commit()
    db_session.rollback()

    with pytest.raises(IntegrityError, match="immutable"):
        db_session.execute(text("DELETE FROM ledger_entries WHERE id = :id"), {"id": entry.id})
        db_session.commit()
    db_session.rollback()


def test_audit_events_immutable_trigger(db_session):
    ev = AuditEvent(event_type="TEST_EVENT", entity_type="SYSTEM", entity_id="1", summary="Initial immutable record")
    db_session.add(ev)
    db_session.commit()

    with pytest.raises(IntegrityError, match="immutable"):
        db_session.execute(text("UPDATE audit_events SET summary = 'tampered' WHERE id = :id"), {"id": ev.id})
        db_session.commit()
    db_session.rollback()

    with pytest.raises(IntegrityError, match="immutable"):
        db_session.execute(text("DELETE FROM audit_events WHERE id = :id"), {"id": ev.id})
        db_session.commit()
    db_session.rollback()


def test_negative_quantity_rejected_by_check_constraint(db_session):
    fund = db_session.scalar(select(Fund))
    sec = db_session.scalar(select(Security).where(Security.symbol == "MSFT"))
    bad = LedgerEntry(
        fund_id=fund.id,
        security_id=sec.id,
        external_trade_id="BAD-QTY",
        entry_type="TRADE",
        account_side="DEBIT",
        trade_side="BUY",
        quantity=Decimal("-5.000000"),
        price=Decimal("400.000000"),
        notional=Decimal("2000.000000"),
        trade_date=date(2026, 12, 1),
        settle_date=date(2026, 12, 2),
    )
    db_session.add(bad)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()
