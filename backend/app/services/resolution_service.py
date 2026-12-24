from __future__ import annotations

import uuid
from datetime import date, datetime, timezone
from decimal import Decimal, ROUND_HALF_UP

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.ledger import CustodianTrade, LedgerEntry, User
from app.models.recon import ReconBreak, ResolutionRequest
from app.services.audit import log_audit_event

Q6 = Decimal("0.000001")


def propose_resolution(
    db: Session,
    *,
    break_id: int,
    action: str,
    rationale: str,
    maker: User,
    proposed_price: Decimal | None = None,
    proposed_qty: Decimal | None = None,
) -> ResolutionRequest:
    brk = db.get(ReconBreak, break_id)
    if not brk:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Reconciliation break not found")
    if brk.status != "OPEN":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Break #{break_id} cannot be proposed while in status '{brk.status}'",
        )

    existing_pending = db.scalar(
        select(ResolutionRequest).where(
            ResolutionRequest.break_id == break_id,
            ResolutionRequest.status == "PENDING",
        )
    )
    if existing_pending:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A pending resolution request already exists for this break",
        )

    req = ResolutionRequest(
        break_id=break_id,
        action=action,
        rationale=rationale.strip(),
        proposed_price=proposed_price.quantize(Q6) if proposed_price is not None else None,
        proposed_qty=proposed_qty.quantize(Q6) if proposed_qty is not None else None,
        maker_id=maker.id,
        status="PENDING",
    )
    brk.status = "PENDING_APPROVAL"
    db.add(req)
    db.flush()

    log_audit_event(
        db,
        event_type="RESOLUTION_PROPOSED",
        entity_type="RECON_BREAK",
        entity_id=brk.id,
        actor=maker,
        summary=f"Proposed {action} on break #{brk.id} ({brk.break_type})",
        payload={
            "resolution_id": req.id,
            "action": action,
            "rationale": req.rationale,
            "external_trade_id": brk.external_trade_id,
        },
    )
    db.commit()
    db.refresh(req)
    return req


def approve_resolution(
    db: Session,
    *,
    resolution_id: int,
    checker: User,
    comment: str = "",
) -> ResolutionRequest:
    req = db.get(ResolutionRequest, resolution_id)
    if not req:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resolution request not found")
    if req.status != "PENDING":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Resolution #{resolution_id} is already '{req.status}'",
        )
    if req.maker_id == checker.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Maker-checker control violated: maker cannot approve their own resolution",
        )

    brk = db.get(ReconBreak, req.break_id)
    if not brk:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Associated break not found")

    adj_group_id: str | None = None
    now = datetime.now(timezone.utc)

    # Atomic balanced double-entry adjustment posting for ADJUST_LEDGER / ACCEPT_CUSTODIAN
    if req.action in ("ADJUST_LEDGER", "ACCEPT_CUSTODIAN"):
        adj_group_id = f"ADJ-{uuid.uuid4().hex[:12].upper()}"
        int_entry = db.get(LedgerEntry, brk.internal_entry_id) if brk.internal_entry_id else None
        cust_trade = db.get(CustodianTrade, brk.custodian_trade_id) if brk.custodian_trade_id else None

        target_qty = req.proposed_qty or (cust_trade.quantity if cust_trade else (int_entry.quantity if int_entry else Decimal("1")))
        target_price = req.proposed_price or (cust_trade.price if cust_trade else (int_entry.price if int_entry else Decimal("1")))
        target_qty = Decimal(target_qty).quantize(Q6, rounding=ROUND_HALF_UP)
        target_price = Decimal(target_price).quantize(Q6, rounding=ROUND_HALF_UP)
        target_notional = (target_qty * target_price).quantize(Q6, rounding=ROUND_HALF_UP)

        trade_side = int_entry.trade_side if int_entry else (cust_trade.trade_side if cust_trade else "BUY")
        t_date = int_entry.trade_date if int_entry else (cust_trade.trade_date if cust_trade else date.today())
        s_date = cust_trade.settle_date if cust_trade else (int_entry.settle_date if int_entry else date.today())
        ext_adj_id = f"{brk.external_trade_id}-{adj_group_id}"

        # Post balanced DEBIT and CREDIT compensating entries (zero net imbalance)
        debit_entry = LedgerEntry(
            batch_id=None,
            fund_id=brk.fund_id,
            security_id=brk.security_id,
            external_trade_id=ext_adj_id,
            entry_type="ADJUSTMENT",
            account_side="DEBIT",
            account_name="PORTFOLIO_SECURITIES" if trade_side == "BUY" else "CASH_SETTLEMENT",
            trade_side=trade_side,
            quantity=target_qty,
            price=target_price,
            notional=target_notional,
            currency="USD",
            trade_date=t_date,
            settle_date=s_date,
            counterparty="RECON_ADJUSTMENT",
            original_entry_id=int_entry.id if int_entry else None,
            adjustment_group_id=adj_group_id,
            maker_id=req.maker_id,
            checker_id=checker.id,
            notes=f"Break #{brk.id} ({req.action}): {req.rationale}",
        )
        credit_entry = LedgerEntry(
            batch_id=None,
            fund_id=brk.fund_id,
            security_id=brk.security_id,
            external_trade_id=ext_adj_id,
            entry_type="ADJUSTMENT",
            account_side="CREDIT",
            account_name="CASH_SETTLEMENT" if trade_side == "BUY" else "PORTFOLIO_SECURITIES",
            trade_side=trade_side,
            quantity=target_qty,
            price=target_price,
            notional=target_notional,
            currency="USD",
            trade_date=t_date,
            settle_date=s_date,
            counterparty="RECON_ADJUSTMENT",
            original_entry_id=int_entry.id if int_entry else None,
            adjustment_group_id=adj_group_id,
            maker_id=req.maker_id,
            checker_id=checker.id,
            notes=f"Offset entry for break #{brk.id} ({req.action})",
        )
        db.add(debit_entry)
        db.add(credit_entry)

    req.status = "APPROVED"
    req.checker_id = checker.id
    req.checker_comment = comment.strip() or "Approved"
    req.adjustment_group_id = adj_group_id
    req.decided_at = now

    brk.status = "WAIVED" if req.action == "WAIVE" else "RESOLVED"
    brk.resolved_at = now

    log_audit_event(
        db,
        event_type="RESOLUTION_APPROVED",
        entity_type="RECON_BREAK",
        entity_id=brk.id,
        actor=checker,
        summary=f"Approved {req.action} on break #{brk.id}; status={brk.status}",
        payload={
            "resolution_id": req.id,
            "maker_id": req.maker_id,
            "checker_id": checker.id,
            "adjustment_group_id": adj_group_id,
            "comment": req.checker_comment,
        },
    )
    db.commit()
    db.refresh(req)
    return req


def reject_resolution(
    db: Session,
    *,
    resolution_id: int,
    checker: User,
    comment: str = "",
) -> ResolutionRequest:
    req = db.get(ResolutionRequest, resolution_id)
    if not req:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resolution request not found")
    if req.status != "PENDING":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Resolution #{resolution_id} is already '{req.status}'",
        )
    if req.maker_id == checker.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Maker-checker control violated: maker cannot reject their own resolution",
        )

    brk = db.get(ReconBreak, req.break_id)
    if not brk:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Associated break not found")

    req.status = "REJECTED"
    req.checker_id = checker.id
    req.checker_comment = comment.strip() or "Rejected"
    req.decided_at = datetime.now(timezone.utc)
    brk.status = "OPEN"

    log_audit_event(
        db,
        event_type="RESOLUTION_REJECTED",
        entity_type="RECON_BREAK",
        entity_id=brk.id,
        actor=checker,
        summary=f"Rejected {req.action} on break #{brk.id}; reopened",
        payload={
            "resolution_id": req.id,
            "maker_id": req.maker_id,
            "checker_id": checker.id,
            "comment": req.checker_comment,
        },
    )
    db.commit()
    db.refresh(req)
    return req
