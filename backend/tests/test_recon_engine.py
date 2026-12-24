from sqlalchemy import func, select

from app.models.ledger import Fund, LedgerEntry, RejectedRow
from app.models.recon import ReconBreak
from app.services.generator import generate_trade_feeds
from app.services.ingest_service import create_ingest_batch, process_trade_batch
from app.services.recon_engine import evaluate_precision_recall, run_reconciliation


def test_ingestion_idempotency_and_dead_letter(db_session):
    fund = db_session.scalar(select(Fund))
    ds = generate_trade_feeds(fund_code=fund.code, trade_count=250, seed=99, break_rate=0.08, malformed_count=6)

    b1 = create_ingest_batch(db_session, fund=fund, source_name="TEST", total_records=0)
    b1 = process_trade_batch(db_session, batch_id=b1.id, internal_rows=ds.internal_trades, custodian_rows=ds.custodian_trades)
    assert b1.status == "COMPLETED"
    assert b1.rejected_records == 6
    rej_count = db_session.scalar(select(func.count(RejectedRow.id)).where(RejectedRow.batch_id == b1.id))
    assert rej_count == 6
    first_ledger_count = db_session.scalar(select(func.count(LedgerEntry.id)))

    # Re-ingest exact same payload -> 0 new rows, all valid rows counted as skipped_duplicates
    b2 = create_ingest_batch(db_session, fund=fund, source_name="TEST_RETRY", total_records=0)
    b2 = process_trade_batch(db_session, batch_id=b2.id, internal_rows=ds.internal_trades, custodian_rows=ds.custodian_trades)
    assert b2.processed_records == 0
    assert b2.skipped_duplicates == b1.processed_records
    assert db_session.scalar(select(func.count(LedgerEntry.id))) == first_ledger_count


def test_recon_precision_recall_and_idempotency(db_session):
    fund = db_session.scalar(select(Fund))
    ds = generate_trade_feeds(fund_code=fund.code, trade_count=600, seed=7, break_rate=0.10, malformed_count=0)

    b = create_ingest_batch(db_session, fund=fund, source_name="RECON_TEST", total_records=0)
    process_trade_batch(db_session, batch_id=b.id, internal_rows=ds.internal_trades, custodian_rows=ds.custodian_trades)

    run1 = run_reconciliation(db_session, fund=fund, batch_id=b.id)
    breaks = list(db_session.scalars(select(ReconBreak).where(ReconBreak.fund_id == fund.id)).all())
    detected = [(brk.external_trade_id, brk.break_type) for brk in breaks]
    scores = evaluate_precision_recall(detected, ds.ground_truth_breaks)

    assert scores["precision"] >= 0.99, f"Low precision: {scores}"
    assert scores["recall"] >= 0.99, f"Low recall: {scores}"
    assert run1.break_count >= len(ds.ground_truth_breaks)

    # Re-run reconciliation -> break count in table must stay identical
    count_before = db_session.scalar(select(func.count(ReconBreak.id)))
    run_reconciliation(db_session, fund=fund, batch_id=b.id)
    count_after = db_session.scalar(select(func.count(ReconBreak.id)))
    assert count_after == count_before
