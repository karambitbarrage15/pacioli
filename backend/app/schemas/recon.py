from datetime import date, datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, Field


class FundResponse(BaseModel):
    id: int
    code: str
    name: str
    base_currency: str
    benchmark_symbol: str
    inception_cash: Decimal
    strategy: str

    model_config = {"from_attributes": True}


class IngestTriggerRequest(BaseModel):
    fund_code: str = "FT-USCORE"
    trade_count: int = Field(default=1500, ge=50, le=100000)
    seed: int = 42
    source_name: str = "PRIME_CUSTODIAN_FEED"


class BatchStatusResponse(BaseModel):
    id: str
    fund_id: int
    source_name: str
    broker_backend: str
    status: str
    total_records: int
    processed_records: int
    skipped_duplicates: int
    rejected_records: int
    error_message: str | None = None
    created_at: datetime
    completed_at: datetime | None = None

    model_config = {"from_attributes": True}


class ReconRunRequest(BaseModel):
    fund_code: str = "FT-USCORE"
    batch_id: str | None = None
    price_tolerance_bps: Decimal | None = None


class ReconRunResponse(BaseModel):
    id: str
    fund_id: int
    batch_id: str | None
    total_internal: int
    total_custodian: int
    matched_count: int
    break_count: int
    match_rate_pct: Decimal
    total_break_notional: Decimal
    price_tolerance_bps: Decimal
    duration_ms: int
    created_at: datetime

    model_config = {"from_attributes": True}


class ReconBreakItem(BaseModel):
    id: int
    recon_run_id: str
    fund_id: int
    fund_code: str
    symbol: str
    break_type: str
    severity: str
    status: str
    external_trade_id: str
    internal_qty: Decimal | None
    custodian_qty: Decimal | None
    internal_price: Decimal | None
    custodian_price: Decimal | None
    internal_settle_date: str | None
    custodian_settle_date: str | None
    notional_diff: Decimal
    detail: str
    created_at: datetime
    resolved_at: datetime | None
    pending_resolution_id: int | None = None
    pending_action: str | None = None
    pending_maker_id: int | None = None


class ReconQueueResponse(BaseModel):
    items: list[ReconBreakItem]
    total: int
    page: int
    page_size: int
    summary: dict[str, Any]


class ProposeResolutionRequest(BaseModel):
    action: str = Field(..., pattern="^(ADJUST_LEDGER|ACCEPT_CUSTODIAN|WAIVE|DISMISS_DUPLICATE)$")
    rationale: str = Field(..., min_length=5, max_length=1000)
    proposed_price: Decimal | None = Field(default=None, gt=0)
    proposed_qty: Decimal | None = Field(default=None, gt=0)


class DecisionRequest(BaseModel):
    comment: str = Field(default="", max_length=1000)


class ResolutionResponse(BaseModel):
    id: int
    break_id: int
    action: str
    rationale: str
    proposed_price: Decimal | None
    proposed_qty: Decimal | None
    maker_id: int
    checker_id: int | None
    status: str
    checker_comment: str | None
    adjustment_group_id: str | None
    created_at: datetime
    decided_at: datetime | None

    model_config = {"from_attributes": True}


class AuditEventResponse(BaseModel):
    id: int
    event_type: str
    entity_type: str
    entity_id: str
    actor_email: str | None
    actor_role: str | None
    summary: str
    payload_json: str | None
    created_at: datetime

    model_config = {"from_attributes": True}


class TradeRecordPayload(BaseModel):
    external_trade_id: str
    fund_code: str
    symbol: str
    trade_side: str
    quantity: Decimal
    price: Decimal
    trade_date: date
    settle_date: date
    currency: str = "USD"
    counterparty: str = "PRIME_BROKER"
