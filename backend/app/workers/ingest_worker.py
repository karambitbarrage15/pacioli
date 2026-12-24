from __future__ import annotations

from typing import Any

from app.core.config import get_settings
from app.services.ingest_service import process_trade_batch


def dispatch_trade_batch(
    db,
    *,
    batch_id: str,
    internal_rows: list[dict[str, Any]],
    custodian_rows: list[dict[str, Any]],
    actor=None,
) -> None:
    """
    Broker abstraction layer: dispatches ingestion to Celery/Redis or in-process execution.
    Celery is imported lazily so serverless deployments (e.g. Vercel) don't require broker deps.
    """
    settings = get_settings()
    backend = settings.broker_backend.lower()

    if backend == "celery":
        from app.core.db import SessionLocal
        from app.workers.celery_app import celery_app

        @celery_app.task(name="pacioli.ingest_trade_batch", bind=True, max_retries=3, default_retry_delay=5)
        def ingest_trade_batch_task(self, bid: str, i_rows: list[dict[str, Any]], c_rows: list[dict[str, Any]]) -> dict[str, Any]:
            worker_db = SessionLocal()
            try:
                batch = process_trade_batch(worker_db, batch_id=bid, internal_rows=i_rows, custodian_rows=c_rows)
                return {
                    "batch_id": batch.id,
                    "status": batch.status,
                    "processed": batch.processed_records,
                    "skipped_duplicates": batch.skipped_duplicates,
                    "rejected": batch.rejected_records,
                }
            except Exception as exc:
                raise self.retry(exc=exc)
            finally:
                worker_db.close()

        ingest_trade_batch_task.delay(batch_id, internal_rows, custodian_rows)
        return

    # Local/serverless mode runs synchronously through the exact same idempotent service
    process_trade_batch(
        db,
        batch_id=batch_id,
        internal_rows=internal_rows,
        custodian_rows=custodian_rows,
        actor=actor,
    )
