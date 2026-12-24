from decimal import Decimal
from pydantic import BaseModel


class HoldingItem(BaseModel):
    symbol: str
    name: str
    sector: str
    quantity: Decimal
    last_price: Decimal
    market_value: Decimal
    weight_pct: Decimal
    unrealized_pnl: Decimal


class TimeSeriesPoint(BaseModel):
    date: str
    nav: float
    benchmark_norm: float
    daily_return_pct: float
    drawdown_pct: float


class HistogramBin(BaseModel):
    bin_label: str
    midpoint_pct: float
    count: int


class ComplianceAlertItem(BaseModel):
    id: int
    fund_id: int
    rule_id: int
    as_of_date: str
    subject: str
    actual_pct: Decimal
    threshold_pct: Decimal
    delta_pct: Decimal
    severity: str
    status: str
    message: str
    policy_ref: str

    model_config = {"from_attributes": True}


class RiskSnapshotResponse(BaseModel):
    fund_code: str
    fund_name: str
    benchmark_symbol: str
    as_of_date: str
    nav: float
    cash_balance: float
    cash_pct: float
    invested_value: float
    daily_pnl: float
    cumulative_return_pct: float
    annualized_volatility_pct: float
    sharpe_ratio: float
    beta: float
    max_drawdown_pct: float
    var_95_hist_pct: float
    var_99_hist_pct: float
    var_95_mc_pct: float
    var_99_mc_pct: float
    var_95_hist_usd: float
    var_95_mc_usd: float
    data_quality_notes: list[str]
    holdings: list[HoldingItem]
    sector_exposure: dict[str, float]
    nav_series: list[TimeSeriesPoint]
    return_histogram: list[HistogramBin]
    compliance_alerts: list[ComplianceAlertItem]
