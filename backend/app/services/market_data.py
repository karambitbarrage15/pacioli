from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

DATA_DIR = Path(__file__).resolve().parents[2] / "data"
PRICES_CSV = DATA_DIR / "market_prices.csv"

SECURITY_UNIVERSE: list[dict] = [
    {"symbol": "SPY", "isin": "US78462F1030", "name": "SPDR S&P 500 ETF Trust", "sector": "Index ETF", "asset_class": "ETF", "is_benchmark": True, "s0": 510.0, "mu": 0.11, "sigma": 0.16, "beta": 1.00},
    {"symbol": "AAPL", "isin": "US0378331005", "name": "Apple Inc.", "sector": "Technology", "asset_class": "EQUITY", "is_benchmark": False, "s0": 195.0, "mu": 0.14, "sigma": 0.25, "beta": 1.18},
    {"symbol": "MSFT", "isin": "US5949181045", "name": "Microsoft Corp.", "sector": "Technology", "asset_class": "EQUITY", "is_benchmark": False, "s0": 410.0, "mu": 0.15, "sigma": 0.24, "beta": 1.12},
    {"symbol": "NVDA", "isin": "US67066G1040", "name": "NVIDIA Corp.", "sector": "Technology", "asset_class": "EQUITY", "is_benchmark": False, "s0": 115.0, "mu": 0.28, "sigma": 0.44, "beta": 1.65},
    {"symbol": "JPM", "isin": "US46625H1005", "name": "JPMorgan Chase & Co.", "sector": "Financials", "asset_class": "EQUITY", "is_benchmark": False, "s0": 198.0, "mu": 0.13, "sigma": 0.22, "beta": 1.08},
    {"symbol": "BLK", "isin": "US09247X1019", "name": "BlackRock Inc.", "sector": "Financials", "asset_class": "EQUITY", "is_benchmark": False, "s0": 820.0, "mu": 0.12, "sigma": 0.23, "beta": 1.14},
    {"symbol": "V", "isin": "US92826C8394", "name": "Visa Inc.", "sector": "Financials", "asset_class": "EQUITY", "is_benchmark": False, "s0": 275.0, "mu": 0.13, "sigma": 0.20, "beta": 0.94},
    {"symbol": "JNJ", "isin": "US4781601046", "name": "Johnson & Johnson", "sector": "Healthcare", "asset_class": "EQUITY", "is_benchmark": False, "s0": 156.0, "mu": 0.07, "sigma": 0.15, "beta": 0.58},
    {"symbol": "UNH", "isin": "US91324P1021", "name": "UnitedHealth Group", "sector": "Healthcare", "asset_class": "EQUITY", "is_benchmark": False, "s0": 515.0, "mu": 0.10, "sigma": 0.20, "beta": 0.72},
    {"symbol": "PG", "isin": "US7427181091", "name": "Procter & Gamble", "sector": "Consumer Staples", "asset_class": "EQUITY", "is_benchmark": False, "s0": 162.0, "mu": 0.08, "sigma": 0.14, "beta": 0.45},
    {"symbol": "KO", "isin": "US1912161007", "name": "Coca-Cola Co.", "sector": "Consumer Staples", "asset_class": "EQUITY", "is_benchmark": False, "s0": 63.0, "mu": 0.07, "sigma": 0.14, "beta": 0.52},
    {"symbol": "XOM", "isin": "US30231G1022", "name": "Exxon Mobil Corp.", "sector": "Energy", "asset_class": "EQUITY", "is_benchmark": False, "s0": 112.0, "mu": 0.09, "sigma": 0.24, "beta": 0.85},
    {"symbol": "CAT", "isin": "US1491231015", "name": "Caterpillar Inc.", "sector": "Industrials", "asset_class": "EQUITY", "is_benchmark": False, "s0": 340.0, "mu": 0.12, "sigma": 0.26, "beta": 1.15},
    {"symbol": "NEE", "isin": "US65339F1012", "name": "NextEra Energy", "sector": "Utilities", "asset_class": "EQUITY", "is_benchmark": False, "s0": 72.0, "mu": 0.08, "sigma": 0.21, "beta": 0.60},
    {"symbol": "AGG", "isin": "US4642872265", "name": "iShares Core U.S. Aggregate Bond ETF", "sector": "Fixed Income", "asset_class": "ETF", "is_benchmark": False, "s0": 98.0, "mu": 0.04, "sigma": 0.06, "beta": 0.05},
]


def _generate_business_days(end_date: date, n_days: int = 504) -> list[date]:
    days: list[date] = []
    cur = end_date
    while len(days) < n_days:
        if cur.weekday() < 5:
            days.append(cur)
        cur -= timedelta(days=1)
    days.reverse()
    return days


def generate_market_prices_csv(
    output_path: Path = PRICES_CSV,
    seed: int = 42,
    n_days: int = 504,
    end_date: date = date(2026, 12, 23),
) -> pd.DataFrame:
    """Generate deterministic single-factor correlated equity/ETF daily close prices."""
    rng = np.random.default_rng(seed)
    dates = _generate_business_days(end_date, n_days)
    dt = 1.0 / 252.0

    # Market factor return series (SPY)
    spy_meta = SECURITY_UNIVERSE[0]
    mkt_shocks = rng.normal(0.0, 1.0, size=n_days)
    mkt_returns = (spy_meta["mu"] - 0.5 * spy_meta["sigma"] ** 2) * dt + spy_meta["sigma"] * np.sqrt(dt) * mkt_shocks

    rows: dict[str, np.ndarray] = {}
    for sec in SECURITY_UNIVERSE:
        sym = sec["symbol"]
        if sym == "SPY":
            rets = mkt_returns
        else:
            beta = sec["beta"]
            idio_var = max(sec["sigma"] ** 2 - (beta * spy_meta["sigma"]) ** 2, 0.0025)
            idio_sigma = np.sqrt(idio_var)
            idio_shocks = rng.normal(0.0, 1.0, size=n_days)
            rets = (
                (sec["mu"] - 0.5 * sec["sigma"] ** 2) * dt
                + beta * (mkt_returns - spy_meta["mu"] * dt)
                + idio_sigma * np.sqrt(dt) * idio_shocks
            )
        prices = sec["s0"] * np.exp(np.cumsum(rets))
        rows[sym] = np.round(prices, 4)

    df = pd.DataFrame(rows, index=pd.Index([d.isoformat() for d in dates], name="date"))
    output_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(output_path)
    return df


def load_market_prices(csv_path: Path = PRICES_CSV) -> pd.DataFrame:
    """Load cached daily close prices; auto-generates deterministic CSV if missing."""
    if not csv_path.exists():
        return generate_market_prices_csv(output_path=csv_path)
    df = pd.read_csv(csv_path, index_col="date")
    df.index = pd.to_datetime(df.index)
    return df.sort_index()
