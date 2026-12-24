from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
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


class ReconRun(Base):
    __tablename__ = "recon_runs"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    fund_id: Mapped[int] = mapped_column(ForeignKey("funds.id"), nullable=False, index=True)
    batch_id: Mapped[str | None] = mapped_column(ForeignKey("ingest_batches.id"), nullable=True)
    total_internal: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_custodian: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    matched_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    break_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    match_rate_pct: Mapped[Decimal] = mapped_column(Numeric(8, 4), default=Decimal("0.0000"), nullable=False)
    total_break_notional: Mapped[Decimal] = mapped_column(Numeric(20, 6), default=Decimal("0.000000"), nullable=False)
    price_tolerance_bps: Mapped[Decimal] = mapped_column(Numeric(10, 4), default=Decimal("1.0000"), nullable=False)
    duration_ms: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    triggered_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class ReconBreak(Base):
    __tablename__ = "recon_breaks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    recon_run_id: Mapped[str] = mapped_column(ForeignKey("recon_runs.id"), nullable=False, index=True)
    fund_id: Mapped[int] = mapped_column(ForeignKey("funds.id"), nullable=False, index=True)
    security_id: Mapped[int] = mapped_column(ForeignKey("securities.id"), nullable=False, index=True)
    fingerprint: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    break_type: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    severity: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(24), default="OPEN", nullable=False, index=True)
    internal_entry_id: Mapped[int | None] = mapped_column(ForeignKey("ledger_entries.id"), nullable=True)
    custodian_trade_id: Mapped[int | None] = mapped_column(ForeignKey("custodian_trades.id"), nullable=True)
    external_trade_id: Mapped[str] = mapped_column(String(80), nullable=False)
    internal_qty: Mapped[Decimal | None] = mapped_column(Numeric(20, 6), nullable=True)
    custodian_qty: Mapped[Decimal | None] = mapped_column(Numeric(20, 6), nullable=True)
    internal_price: Mapped[Decimal | None] = mapped_column(Numeric(20, 6), nullable=True)
    custodian_price: Mapped[Decimal | None] = mapped_column(Numeric(20, 6), nullable=True)
    internal_settle_date: Mapped[str | None] = mapped_column(String(16), nullable=True)
    custodian_settle_date: Mapped[str | None] = mapped_column(String(16), nullable=True)
    notional_diff: Mapped[Decimal] = mapped_column(Numeric(20, 6), default=Decimal("0.000000"), nullable=False)
    detail: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    security = relationship("Security", lazy="joined")
    fund = relationship("Fund", lazy="joined")

    __table_args__ = (
        CheckConstraint(
            "break_type IN ('PRICE_BREAK','QTY_BREAK','DUPLICATE','MISSING_IN_CUSTODIAN','MISSING_IN_INTERNAL','SETTLEMENT_DELAY')",
            name="ck_recon_breaks_type",
        ),
        CheckConstraint("severity IN ('LOW','MEDIUM','HIGH','CRITICAL')", name="ck_recon_breaks_severity"),
        CheckConstraint(
            "status IN ('OPEN','PENDING_APPROVAL','RESOLVED','WAIVED')",
            name="ck_recon_breaks_status",
        ),
        Index("ix_recon_breaks_filter", "fund_id", "status", "break_type", "severity"),
    )


class ResolutionRequest(Base):
    __tablename__ = "resolution_requests"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    break_id: Mapped[int] = mapped_column(ForeignKey("recon_breaks.id"), nullable=False, index=True)
    action: Mapped[str] = mapped_column(String(32), nullable=False)  # ADJUST_LEDGER | ACCEPT_CUSTODIAN | WAIVE | DISMISS_DUPLICATE
    rationale: Mapped[str] = mapped_column(Text, nullable=False)
    proposed_price: Mapped[Decimal | None] = mapped_column(Numeric(20, 6), nullable=True)
    proposed_qty: Mapped[Decimal | None] = mapped_column(Numeric(20, 6), nullable=True)
    maker_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    checker_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    status: Mapped[str] = mapped_column(String(24), default="PENDING", nullable=False, index=True)
    checker_comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    adjustment_group_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        CheckConstraint(
            "action IN ('ADJUST_LEDGER','ACCEPT_CUSTODIAN','WAIVE','DISMISS_DUPLICATE')",
            name="ck_resolution_action",
        ),
        CheckConstraint("status IN ('PENDING','APPROVED','REJECTED')", name="ck_resolution_status"),
    )


class AuditEvent(Base):
    """Append-only audit trail (DB trigger prevents UPDATE/DELETE)."""

    __tablename__ = "audit_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    event_type: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    entity_type: Mapped[str] = mapped_column(String(48), nullable=False)
    entity_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    actor_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    actor_email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    actor_role: Mapped[str | None] = mapped_column(String(24), nullable=True)
    summary: Mapped[str] = mapped_column(String(255), nullable=False)
    payload_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False, index=True)


class ComplianceRule(Base):
    __tablename__ = "compliance_rules"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    fund_id: Mapped[int] = mapped_column(ForeignKey("funds.id"), nullable=False, index=True)
    rule_code: Mapped[str] = mapped_column(String(48), nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    rule_type: Mapped[str] = mapped_column(String(32), nullable=False)  # MAX_POSITION | MAX_SECTOR | MIN_CASH
    threshold_pct: Mapped[Decimal] = mapped_column(Numeric(8, 4), nullable=False)
    severity: Mapped[str] = mapped_column(String(16), default="HIGH", nullable=False)
    policy_ref: Mapped[str] = mapped_column(String(64), default="IPS-2026-SEC-4", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    __table_args__ = (
        UniqueConstraint("fund_id", "rule_code", name="uq_compliance_fund_code"),
        CheckConstraint("rule_type IN ('MAX_POSITION','MAX_SECTOR','MIN_CASH')", name="ck_compliance_rule_type"),
    )


class ComplianceAlert(Base):
    __tablename__ = "compliance_alerts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    fund_id: Mapped[int] = mapped_column(ForeignKey("funds.id"), nullable=False, index=True)
    rule_id: Mapped[int] = mapped_column(ForeignKey("compliance_rules.id"), nullable=False)
    as_of_date: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    subject: Mapped[str] = mapped_column(String(64), nullable=False)
    actual_pct: Mapped[Decimal] = mapped_column(Numeric(8, 4), nullable=False)
    threshold_pct: Mapped[Decimal] = mapped_column(Numeric(8, 4), nullable=False)
    delta_pct: Mapped[Decimal] = mapped_column(Numeric(8, 4), nullable=False)
    severity: Mapped[str] = mapped_column(String(16), nullable=False)
    status: Mapped[str] = mapped_column(String(16), default="OPEN", nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    policy_ref: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    __table_args__ = (
        UniqueConstraint("fund_id", "rule_id", "as_of_date", "subject", name="uq_compliance_alert_key"),
    )
