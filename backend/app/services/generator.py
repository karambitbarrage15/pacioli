from __future__ import annotations

import argparse
import json
import random
from dataclasses import dataclass, asdict
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from typing import Any

from app.services.market_data import load_market_prices, SECURITY_UNIVERSE

Q6 = Decimal("0.000001")
Q4 = Decimal("0.0001")


def _next_business_day(d: date, n: int = 1) -> date:
    cur = d
    added = 0
    while added < n:
        cur += timedelta(days=1)
        if cur.weekday() < 5:
            added += 1
    return cur


@dataclass
class GeneratedDataset:
    internal_trades: list[dict[str, Any]]
    custodian_trades: list[dict[str, Any]]
    ground_truth_breaks: list[dict[str, Any]]
    summary: dict[str, int]


def generate_trade_feeds(
    fund_code: str = "FT-USCORE",
    trade_count: int = 1500,
    seed: int = 42,
    break_rate: float = 0.06,
    malformed_count: int = 5,
    id_prefix: str = "TRD",
) -> GeneratedDataset:
    """
    Generate paired internal ledger and custodian statement feeds with labeled breaks.
    Deterministic for a given seed and parameters.
    """
    rng = random.Random(seed)
    prices_df = load_market_prices()
    trade_dates = [ts.date() for ts in prices_df.index[-252:]]  # Last 1 trading year
    tradable = [s["symbol"] for s in SECURITY_UNIVERSE if not s["is_benchmark"]]

    # Bias weights slightly on FT-USCORE so a concentration/sector rule fires naturally in demo
    if fund_code == "FT-USCORE":
        weights = [
            24 if sym == "NVDA" else
            18 if sym == "MSFT" else
            14 if sym == "AAPL" else
            10 if sym in ("JPM", "BLK") else
            5
            for sym in tradable
        ]
    else:
        weights = [
            20 if sym == "AGG" else
            14 if sym in ("JNJ", "PG", "KO") else
            10 if sym in ("JPM", "NEE", "UNH") else
            4
            for sym in tradable
        ]

    # Track running holdings so SELLs stay realistic (no runaway accidental shorts)
    holdings: dict[str, int] = {sym: 0 for sym in tradable}

    internal_trades: list[dict[str, Any]] = []
    custodian_trades: list[dict[str, Any]] = []
    ground_truth: list[dict[str, Any]] = []
    break_counts: dict[str, int] = {
        "PRICE_BREAK": 0,
        "QTY_BREAK": 0,
        "DUPLICATE": 0,
        "MISSING_IN_CUSTODIAN": 0,
        "MISSING_IN_INTERNAL": 0,
        "SETTLEMENT_DELAY": 0,
    }

    break_types = list(break_counts.keys())
    break_weights = [24, 20, 12, 16, 12, 16]

    for i in range(1, trade_count + 1):
        sym = rng.choices(tradable, weights=weights, k=1)[0]
        t_date = trade_dates[int((i - 1) * len(trade_dates) / trade_count)]
        s_date = _next_business_day(t_date, 1)  # T+1 US settlement
        ref_px = Decimal(str(prices_df.loc[t_date.isoformat(), sym])).quantize(Q4, rounding=ROUND_HALF_UP)

        # Keep books net-long so portfolio risk metrics are intuitive
        if holdings[sym] > 400 and rng.random() < 0.30:
            side = "SELL"
            qty_int = rng.randint(25, min(200, holdings[sym] - 100))
            holdings[sym] -= qty_int
        else:
            side = "BUY"
            qty_int = rng.randint(20, 180)
            holdings[sym] += qty_int

        qty = Decimal(qty_int).quantize(Q6)
        slip_bps = Decimal(str(rng.uniform(-4.0, 4.0)))
        price = (ref_px * (Decimal("1") + slip_bps / Decimal("10000"))).quantize(Q4, rounding=ROUND_HALF_UP)
        ext_id = f"{id_prefix}-{fund_code}-{seed}-{i:06d}"
        counterparty = rng.choice(["GOLDMAN_PB", "JPM_CLEARING", "MORGAN_STANLEY", "CITIBANK_CS"])

        internal_row = {
            "external_trade_id": ext_id,
            "fund_code": fund_code,
            "symbol": sym,
            "trade_side": side,
            "quantity": str(qty),
            "price": str(price),
            "trade_date": t_date.isoformat(),
            "settle_date": s_date.isoformat(),
            "currency": "USD",
            "counterparty": counterparty,
        }

        cust_row = {
            "external_trade_id": ext_id,
            "custodian_ref": f"CUST-{fund_code}-{seed}-{i:06d}",
            "source": "CUSTODIAN_A",
            "fund_code": fund_code,
            "symbol": sym,
            "trade_side": side,
            "quantity": str(qty),
            "price": str(price),
            "trade_date": t_date.isoformat(),
            "settle_date": s_date.isoformat(),
            "currency": "USD",
        }

        inject = rng.random() < break_rate
        if not inject:
            internal_trades.append(internal_row)
            custodian_trades.append(cust_row)
            continue

        btype = rng.choices(break_types, weights=break_weights, k=1)[0]
        break_counts[btype] += 1

        if btype == "PRICE_BREAK":
            # Shift price well outside 1 bp tolerance (8 to 85 bps)
            delta_bps = Decimal(str(rng.choice([-1, 1]) * rng.uniform(12.0, 85.0)))
            cust_px = (price * (Decimal("1") + delta_bps / Decimal("10000"))).quantize(Q4, rounding=ROUND_HALF_UP)
            if cust_px == price:
                cust_px = (price + Decimal("0.2500")).quantize(Q4)
            cust_row["price"] = str(cust_px)
            internal_trades.append(internal_row)
            custodian_trades.append(cust_row)
            ground_truth.append({"external_trade_id": ext_id, "break_type": btype})

        elif btype == "QTY_BREAK":
            diff = rng.choice([5, 10, 15, 25])
            cust_qty = (qty + Decimal(diff)).quantize(Q6)
            cust_row["quantity"] = str(cust_qty)
            internal_trades.append(internal_row)
            custodian_trades.append(cust_row)
            ground_truth.append({"external_trade_id": ext_id, "break_type": btype})

        elif btype == "DUPLICATE":
            dup_row = dict(cust_row)
            dup_row["custodian_ref"] = f"CUST-{fund_code}-{seed}-{i:06d}-DUP"
            internal_trades.append(internal_row)
            custodian_trades.append(cust_row)
            custodian_trades.append(dup_row)
            ground_truth.append({"external_trade_id": ext_id, "break_type": btype})

        elif btype == "MISSING_IN_CUSTODIAN":
            internal_trades.append(internal_row)
            ground_truth.append({"external_trade_id": ext_id, "break_type": btype})

        elif btype == "MISSING_IN_INTERNAL":
            custodian_trades.append(cust_row)
            ground_truth.append({"external_trade_id": ext_id, "break_type": btype})

        elif btype == "SETTLEMENT_DELAY":
            cust_row["settle_date"] = _next_business_day(s_date, rng.choice([1, 2])).isoformat()
            internal_trades.append(internal_row)
            custodian_trades.append(cust_row)
            ground_truth.append({"external_trade_id": ext_id, "break_type": btype})

    # Inject a few malformed rows to verify dead-letter / validation handling
    for m in range(malformed_count):
        if m % 2 == 0:
            internal_trades.append(
                {
                    "external_trade_id": f"BAD-INT-{seed}-{m}",
                    "fund_code": fund_code,
                    "symbol": "UNKNOWN_TICKER",
                    "trade_side": "BUY",
                    "quantity": "10",
                    "price": "100.00",
                    "trade_date": trade_dates[-1].isoformat(),
                    "settle_date": _next_business_day(trade_dates[-1], 1).isoformat(),
                }
            )
        else:
            custodian_trades.append(
                {
                    "external_trade_id": f"BAD-CUST-{seed}-{m}",
                    "custodian_ref": f"BAD-CREF-{seed}-{m}",
                    "fund_code": fund_code,
                    "symbol": "AAPL",
                    "trade_side": "BUY",
                    "quantity": "-25",
                    "price": "NOT_A_DECIMAL",
                    "trade_date": trade_dates[-1].isoformat(),
                    "settle_date": _next_business_day(trade_dates[-1], 1).isoformat(),
                }
            )

    summary = {
        "internal_rows": len(internal_trades),
        "custodian_rows": len(custodian_trades),
        "total_labeled_breaks": len(ground_truth),
        "malformed_injected": malformed_count,
        **break_counts,
    }
    return GeneratedDataset(
        internal_trades=internal_trades,
        custodian_trades=custodian_trades,
        ground_truth_breaks=ground_truth,
        summary=summary,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate synthetic internal and custodian trade feeds.")
    parser.add_argument("--fund-code", default="FT-USCORE")
    parser.add_argument("--trades", type=int, default=5000)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--out-dir", default="data/generated")
    args = parser.parse_args()

    ds = generate_trade_feeds(fund_code=args.fund_code, trade_count=args.trades, seed=args.seed)
    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / "internal_trades.json").write_text(json.dumps(ds.internal_trades))
    (out / "custodian_trades.json").write_text(json.dumps(ds.custodian_trades))
    (out / "ground_truth.json").write_text(json.dumps(ds.ground_truth_breaks, indent=2))
    print(json.dumps(asdict(ds)["summary"], indent=2))


if __name__ == "__main__":
    main()
