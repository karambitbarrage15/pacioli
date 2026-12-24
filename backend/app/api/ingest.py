from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.security import Role, get_current_user, require_roles
from app.models.ledger import Fund, IngestBatch, RejectedRow, User
from app.schemas.recon import BatchStatusResponse, IngestTriggerRequest
from app.services.generator import generate_trade_feeds
from app.services.ingest_service import create_ingest_batch
from app.workers.ingest_worker import dispatch_trade_batch

router = APIRouter(prefix="/ingest", tags=["ingestion"])


@router.post("/trigger", response_model=BatchStatusResponse)
def trigger_ingestion(
    payload: IngestTriggerRequest,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles(Role.ANALYST, Role.MANAGER)),
):
    fund = db.scalar(select(Fund).where(Fund.code == payload.fund_code.upper()))
    if not fund:
        raise HTTPException(status_code=404, detail=f"Fund '{payload.fund_code}' not found")

    ds = generate_trade_feeds(
        fund_code=fund.code,
        trade_count=payload.trade_count,
        seed=payload.seed,
        break_rate=0.06,
        malformed_count=4,
    )
    batch = create_ingest_batch(
        db,
        fund=fund,
        source_name=payload.source_name,
        total_records=len(ds.internal_trades) + len(ds.custodian_trades),
        actor=user,
    )
    dispatch_trade_batch(
        db,
        batch_id=batch.id,
        internal_rows=ds.internal_trades,
        custodian_rows=ds.custodian_trades,
        actor=user,
    )
    db.refresh(batch)
    return BatchStatusResponse.model_validate(batch)


@router.get("/batches", response_model=list[BatchStatusResponse])
def list_batches(
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    rows = list(db.scalars(select(IngestBatch).order_by(IngestBatch.created_at.desc()).limit(30)).all())
    return [BatchStatusResponse.model_validate(r) for r in rows]


@router.get("/batches/{batch_id}", response_model=BatchStatusResponse)
def get_batch(
    batch_id: str,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    batch = db.get(IngestBatch, batch_id)
    if not batch:
        raise HTTPException(status_code=404, detail="Batch not found")
    return BatchStatusResponse.model_validate(batch)


@router.get("/batches/{batch_id}/rejected")
def list_rejected_rows(
    batch_id: str,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    rows = list(db.scalars(select(RejectedRow).where(RejectedRow.batch_id == batch_id).limit(100)).all())
    return [
        {
            "id": r.id,
            "source": r.source,
            "reason": r.reason,
            "raw_payload": r.raw_payload,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]
