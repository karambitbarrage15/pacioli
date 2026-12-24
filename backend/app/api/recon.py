from decimal import Decimal
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.security import Role, get_current_user, require_roles
from app.models.ledger import Fund, Security, User
from app.models.recon import AuditEvent, ReconBreak, ReconRun, ResolutionRequest
from app.schemas.recon import (
    AuditEventResponse,
    DecisionRequest,
    ProposeResolutionRequest,
    ReconBreakItem,
    ReconQueueResponse,
    ReconRunRequest,
    ReconRunResponse,
    ResolutionResponse,
)
from app.services.recon_engine import run_reconciliation
from app.services.resolution_service import (
    approve_resolution,
    propose_resolution,
    reject_resolution,
)

router = APIRouter(tags=["reconciliation"])


@router.post("/recon/run", response_model=ReconRunResponse)
def trigger_recon_run(
    payload: ReconRunRequest,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles(Role.ANALYST, Role.MANAGER)),
):
    fund = db.scalar(select(Fund).where(Fund.code == payload.fund_code.upper()))
    if not fund:
        raise HTTPException(status_code=404, detail=f"Fund '{payload.fund_code}' not found")
    run = run_reconciliation(
        db,
        fund=fund,
        batch_id=payload.batch_id,
        price_tolerance_bps=payload.price_tolerance_bps,
        actor=user,
    )
    return ReconRunResponse.model_validate(run)


@router.get("/recon/runs", response_model=list[ReconRunResponse])
def list_recon_runs(
    fund_code: str | None = None,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    q = select(ReconRun).order_by(ReconRun.created_at.desc()).limit(25)
    if fund_code:
        fund = db.scalar(select(Fund).where(Fund.code == fund_code.upper()))
        if fund:
            q = q.where(ReconRun.fund_id == fund.id)
    return [ReconRunResponse.model_validate(r) for r in db.scalars(q).all()]


@router.get("/recon/breaks", response_model=ReconQueueResponse)
def list_recon_breaks(
    fund_code: str | None = None,
    break_type: str | None = None,
    severity: str | None = None,
    status_filter: str | None = Query(default=None, alias="status"),
    search: str | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    filters = []
    if fund_code:
        fund = db.scalar(select(Fund).where(Fund.code == fund_code.upper()))
        if not fund:
            raise HTTPException(status_code=404, detail=f"Fund '{fund_code}' not found")
        filters.append(ReconBreak.fund_id == fund.id)
    if break_type:
        filters.append(ReconBreak.break_type == break_type.upper())
    if severity:
        filters.append(ReconBreak.severity == severity.upper())
    if status_filter:
        filters.append(ReconBreak.status == status_filter.upper())
    if search:
        like_term = f"%{search.strip()}%"
        filters.append(ReconBreak.external_trade_id.ilike(like_term) | ReconBreak.detail.ilike(like_term))

    total = db.scalar(select(func.count(ReconBreak.id)).where(*filters)) or 0
    total_notional = db.scalar(select(func.coalesce(func.sum(ReconBreak.notional_diff), 0)).where(*filters)) or Decimal("0")

    rows = list(
        db.scalars(
            select(ReconBreak)
            .where(*filters)
            .order_by(ReconBreak.notional_diff.desc(), ReconBreak.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        ).all()
    )

    # Fetch pending resolutions for visible page
    break_ids = [r.id for r in rows]
    pending_map: dict[int, ResolutionRequest] = {}
    if break_ids:
        pendings = db.scalars(
            select(ResolutionRequest).where(
                ResolutionRequest.break_id.in_(break_ids),
                ResolutionRequest.status == "PENDING",
            )
        ).all()
        pending_map = {p.break_id: p for p in pendings}

    sec_map = {s.id: s.symbol for s in db.scalars(select(Security)).all()}
    fund_map = {f.id: f.code for f in db.scalars(select(Fund)).all()}

    items = []
    for b in rows:
        p = pending_map.get(b.id)
        items.append(
            ReconBreakItem(
                id=b.id,
                recon_run_id=b.recon_run_id,
                fund_id=b.fund_id,
                fund_code=fund_map.get(b.fund_id, "N/A"),
                symbol=sec_map.get(b.security_id, "N/A"),
                break_type=b.break_type,
                severity=b.severity,
                status=b.status,
                external_trade_id=b.external_trade_id,
                internal_qty=b.internal_qty,
                custodian_qty=b.custodian_qty,
                internal_price=b.internal_price,
                custodian_price=b.custodian_price,
                internal_settle_date=b.internal_settle_date,
                custodian_settle_date=b.custodian_settle_date,
                notional_diff=b.notional_diff,
                detail=b.detail,
                created_at=b.created_at,
                resolved_at=b.resolved_at,
                pending_resolution_id=p.id if p else None,
                pending_action=p.action if p else None,
                pending_maker_id=p.maker_id if p else None,
            )
        )

    # Summary counters across fund (unfiltered by break_type/status for KPI strip)
    base_filters = []
    if fund_code:
        fund = db.scalar(select(Fund).where(Fund.code == fund_code.upper()))
        if fund:
            base_filters.append(ReconBreak.fund_id == fund.id)
    status_rows = db.execute(
        select(ReconBreak.status, func.count(ReconBreak.id)).where(*base_filters).group_by(ReconBreak.status)
    ).all()
    status_counts = {s: int(c) for s, c in status_rows}

    return ReconQueueResponse(
        items=items,
        total=int(total),
        page=page,
        page_size=page_size,
        summary={
            "filtered_total_notional": round(float(total_notional), 2),
            "open_count": status_counts.get("OPEN", 0),
            "pending_approval_count": status_counts.get("PENDING_APPROVAL", 0),
            "resolved_count": status_counts.get("RESOLVED", 0),
            "waived_count": status_counts.get("WAIVED", 0),
        },
    )


@router.post("/recon/breaks/{break_id}/propose", response_model=ResolutionResponse)
def propose_break_resolution(
    break_id: int,
    payload: ProposeResolutionRequest,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles(Role.ANALYST, Role.MANAGER)),
):
    req = propose_resolution(
        db,
        break_id=break_id,
        action=payload.action,
        rationale=payload.rationale,
        maker=user,
        proposed_price=payload.proposed_price,
        proposed_qty=payload.proposed_qty,
    )
    return ResolutionResponse.model_validate(req)


@router.post("/recon/resolutions/{resolution_id}/approve", response_model=ResolutionResponse)
def approve_break_resolution(
    resolution_id: int,
    payload: DecisionRequest,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles(Role.MANAGER)),
):
    req = approve_resolution(db, resolution_id=resolution_id, checker=user, comment=payload.comment)
    return ResolutionResponse.model_validate(req)


@router.post("/recon/resolutions/{resolution_id}/reject", response_model=ResolutionResponse)
def reject_break_resolution(
    resolution_id: int,
    payload: DecisionRequest,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles(Role.MANAGER)),
):
    req = reject_resolution(db, resolution_id=resolution_id, checker=user, comment=payload.comment)
    return ResolutionResponse.model_validate(req)


@router.get("/audit", response_model=list[AuditEventResponse])
def list_audit_events(
    event_type: str | None = None,
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    q = select(AuditEvent).order_by(AuditEvent.created_at.desc(), AuditEvent.id.desc()).limit(limit)
    if event_type:
        q = q.where(AuditEvent.event_type == event_type.upper())
    return [AuditEventResponse.model_validate(ev) for ev in db.scalars(q).all()]
