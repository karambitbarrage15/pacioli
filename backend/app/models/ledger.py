from datetime import date, datetime, timezone
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(20), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    __table_args__ = (
        CheckConstraint("role IN ('ANALYST', 'MANAGER', 'AUDITOR')", name="ck_users_role"),
    )


class Fund(Base):
    __tablename__ = "funds"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    base_currency: Mapped[str] = mapped_column(String(8), default="USD", nullable=False)
    benchmark_symbol: Mapped[str] = mapped_column(String(24), default="SPY", nullable=False)
    inception_cash: Mapped[Decimal] = mapped_column(Numeric(20, 6), default=Decimal("10000000.000000"), nullable=False)
    strategy: Mapped[str] = mapped_column(String(120), default="US Core Equity", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    __table_args__ = (
        CheckConstraint("inception_cash >= 0", name="ck_funds_inception_cash_nonneg"),
    )


class Security(Base):
    __tablename__ = "securities"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    symbol: Mapped[str] = mapped_column(String(24), unique=True, nullable=False, index=True)
    isin: Mapped[str] = mapped_column(String(24), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    asset_class: Mapped[str] = mapped_column(String(40), default="EQUITY", nullable=False)
    sector: Mapped[str] = mapped_column(String(64), nullable=False)
    currency: Mapped[str] = mapped_column(String(8), default="USD", nullable=False)
    is_benchmark: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


class IngestBatch(Base):
    __tablename__ = "ingest_batches"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    fund_id: Mapped[int] = mapped_column(ForeignKey("funds.id"), nullable=False)
    source_name: Mapped[str] = mapped_column(String(80), nullable=False)
    broker_backend: Mapped[str] = mapped_column(String(32), default="inprocess", nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="PENDING", nullable=False)
    total_records: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    processed_records: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    skipped_duplicates: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    rejected_records: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        CheckConstraint(
            "status IN ('PENDING', 'PROCESSING', 'COMPLETED', 'FAILED')",
            name="ck_ingest_batches_status",
        ),
    )


class RejectedRow(Base):
    __tablename__ = "rejected_rows"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    batch_id: Mapped[str] = mapped_column(ForeignKey("ingest_batches.id"), nullable=False, index=True)
    source: Mapped[str] = mapped_column(String(24), nullable=False)
    raw_payload: Mapped[str] = mapped_column(Text, nullable=False)
    reason: Mapped[str] = mapped_column(String(255), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class LedgerEntry(Base):
    """Immutable double-entry trade & adjustment ledger (no UPDATE/DELETE allowed by DB trigger)."""

    __tablename__ = "ledger_entries"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    batch_id: Mapped[str | None] = mapped_column(ForeignKey("ingest_batches.id"), nullable=True, index=True)
    fund_id: Mapped[int] = mapped_column(ForeignKey("funds.id"), nullable=False, index=True)
    security_id: Mapped[int] = mapped_column(ForeignKey("securities.id"), nullable=False, index=True)
    external_trade_id: Mapped[str] = mapped_column(String(80), nullable=False)
    entry_type: Mapped[str] = mapped_column(String(24), default="TRADE", nullable=False)
    account_side: Mapped[str] = mapped_column(String(12), nullable=False)  # DEBIT | CREDIT
    account_name: Mapped[str] = mapped_column(String(48), default="PORTFOLIO_SECURITIES", nullable=False)
    trade_side: Mapped[str] = mapped_column(String(8), nullable=False)  # BUY | SELL
    quantity: Mapped[Decimal] = mapped_column(Numeric(20, 6), nullable=False)
    price: Mapped[Decimal] = mapped_column(Numeric(20, 6), nullable=False)
    notional: Mapped[Decimal] = mapped_column(Numeric(20, 6), nullable=False)
    currency: Mapped[str] = mapped_column(String(8), default="USD", nullable=False)
    trade_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    settle_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    counterparty: Mapped[str] = mapped_column(String(80), default="PRIME_BROKER", nullable=False)
    original_entry_id: Mapped[int | None] = mapped_column(ForeignKey("ledger_entries.id"), nullable=True)
    adjustment_group_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    maker_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    checker_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    security: Mapped["Security"] = relationship("Security", lazy="joined")
    fund: Mapped["Fund"] = relationship("Fund", lazy="joined")

    __table_args__ = (
        UniqueConstraint("external_trade_id", "account_side", "entry_type", name="uq_ledger_ext_side_type"),
        CheckConstraint("account_side IN ('DEBIT', 'CREDIT')", name="ck_ledger_account_side"),
        CheckConstraint("trade_side IN ('BUY', 'SELL')", name="ck_ledger_trade_side"),
        CheckConstraint("entry_type IN ('TRADE', 'ADJUSTMENT', 'REVERSAL')", name="ck_ledger_entry_type"),
        CheckConstraint("quantity > 0", name="ck_ledger_qty_pos"),
        CheckConstraint("price > 0", name="ck_ledger_price_pos"),
        CheckConstraint("notional > 0", name="ck_ledger_notional_pos"),
        Index("ix_ledger_match_composite", "fund_id", "security_id", "trade_date", "trade_side"),
    )


class CustodianTrade(Base):
    __tablename__ = "custodian_trades"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    batch_id: Mapped[str | None] = mapped_column(ForeignKey("ingest_batches.id"), nullable=True, index=True)
    fund_id: Mapped[int] = mapped_column(ForeignKey("funds.id"), nullable=False, index=True)
    security_id: Mapped[int] = mapped_column(ForeignKey("securities.id"), nullable=False, index=True)
    source: Mapped[str] = mapped_column(String(48), default="CUSTODIAN_A", nullable=False)
    external_trade_id: Mapped[str] = mapped_column(String(80), nullable=False)
    trade_side: Mapped[str] = mapped_column(String(8), nullable=False)
    quantity: Mapped[Decimal] = mapped_column(Numeric(20, 6), nullable=False)
    price: Mapped[Decimal] = mapped_column(Numeric(20, 6), nullable=False)
    notional: Mapped[Decimal] = mapped_column(Numeric(20, 6), nullable=False)
    currency: Mapped[str] = mapped_column(String(8), default="USD", nullable=False)
    trade_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    settle_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    custodian_ref: Mapped[str] = mapped_column(String(80), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    security: Mapped["Security"] = relationship("Security", lazy="joined")
    fund: Mapped["Fund"] = relationship("Fund", lazy="joined")

    __table_args__ = (
        UniqueConstraint("source", "custodian_ref", name="uq_custodian_source_ref"),
        CheckConstraint("trade_side IN ('BUY', 'SELL')", name="ck_custodian_trade_side"),
        CheckConstraint("quantity > 0", name="ck_custodian_qty_pos"),
        CheckConstraint("price > 0", name="ck_custodian_price_pos"),
        CheckConstraint("notional > 0", name="ck_custodian_notional_pos"),
        Index("ix_custodian_match_composite", "fund_id", "security_id", "trade_date", "trade_side"),
    )
