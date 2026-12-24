from __future__ import annotations

import argparse
import json
import sys
import tempfile
import time
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import app.core.db as db_module
from app.models.ledger import Fund, Security
from app.models.recon import ReconBreak
from app.services.generator import generate_trade_feeds
from app.services.ingest_service import create_ingest_batch, process_trade_batch
from app.services.market_data import SECURITY_UNIVERSE, generate_market_prices_csv, PRICES_CSV
from app.services.recon_engine import evaluate_precision_recall, run_reconciliation
from sqlalchemy import select


def run_benchmark(trade_count: int = 100000, seed: int = 42) -> dict:
    if not PRICES_CSV.exists():
        generate_market_prices_csv()

    with tempfile.TemporaryDirectory() as tmp:
        db_path = Path(tmp) / "bench.db"
        eng = db_module.reconfigure_database(f"sqlite:///{db_path.as_posix()}")
        db_module.init_db(eng)
        db = db_module.SessionLocal()
        try:
            for s in SECURITY_UNIVERSE:
                db.add(
                    Security(
                        symbol=s["symbol"],
                        isin=s["isin"],
                        name=s["name"],
                        asset_class=s["asset_class"],
                        sector=s["sector"],
                        currency="USD",
                        is_benchmark=s["is_benchmark"],
                    )
                )
            fund = Fund(
                code="FT-BENCH",
                name="Benchmark Core Fund",
                base_currency="USD",
                benchmark_symbol="SPY",
                inception_cash=Decimal("500000000.000000"),
                strategy="Scale Benchmark",
            )
            db.add(fund)
            db.commit()
            db.refresh(fund)

            t_gen0 = time.perf_counter()
            ds = generate_trade_feeds(
                fund_code=fund.code,
                trade_count=trade_count,
                seed=seed,
                break_rate=0.04,
                malformed_count=10,
                id_prefix="BNCH",
            )
            gen_s = time.perf_counter() - t_gen0

            t_ing0 = time.perf_counter()
            batch = create_ingest_batch(db, fund=fund, source_name="BENCH_FEED", total_records=0)
            batch = process_trade_batch(
                db,
                batch_id=batch.id,
                internal_rows=ds.internal_trades,
                custodian_rows=ds.custodian_trades,
                chunk_size=5000,
            )
            ing_s = time.perf_counter() - t_ing0

            t_rec0 = time.perf_counter()
            run = run_reconciliation(db, fund=fund, batch_id=batch.id)
            rec_s = time.perf_counter() - t_rec0

            breaks = db.execute(select(ReconBreak.external_trade_id, ReconBreak.break_type)).all()
            detected = [(r[0], r[1]) for r in breaks]
            scores = evaluate_precision_recall(detected, ds.ground_truth_breaks)

            total_rows = batch.processed_records
            report = {
                "trade_pairs": trade_count,
                "total_rows_ingested": total_rows,
                "rejected_malformed_rows": batch.rejected_records,
                "labeled_ground_truth_breaks": len(ds.ground_truth_breaks),
                "match_rate_pct": float(run.match_rate_pct),
                "generate_seconds": round(gen_s, 3),
                "ingest_seconds": round(ing_s, 3),
                "ingest_rows_per_sec": round(total_rows / ing_s, 1) if ing_s > 0 else 0,
                "recon_seconds": round(rec_s, 3),
                "recon_trades_per_sec": round(trade_count / rec_s, 1) if rec_s > 0 else 0,
                "classification_scores": scores,
                "db_engine": eng.dialect.name,
            }
            return report
        finally:
            try:
                db.close()
            finally:
                eng.dispose()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--trades", type=int, default=100000)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--out", default="../docs/benchmarks.json")
    args = parser.parse_args()

    report = run_benchmark(trade_count=args.trades, seed=args.seed)
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
