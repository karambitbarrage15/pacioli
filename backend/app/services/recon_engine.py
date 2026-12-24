from __future__ import annotations

import hashlib
import time
import uuid
from collections import defaultdict
from decimal import Decimal, ROUND_HALF_UP
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.ledger import CustodianTrade, Fund, LedgerEntry, Security
from app.models.recon import ReconBreak, ReconRun
from app.services.audit import log_audit_event

Q6 = Decimal("0.000001")
Q4 = Decimal("0.0001")


def _classify_severity(notional_diff: Decimal, break_type: str) -> str:
    abs_diff = abs(notional_diff)
    if break_type in ("MISSING_IN_CUSTODIAN", "MISSING_IN_INTERNAL", "DUPLICATE") and abs_diff >= Decimal("25000"):
        return "CRITICAL"
    if abs_diff >= Decimal("10000"):
        return "CRITICAL"
    if abs_diff >= Decimal("1000") or break_type in ("MISSING_IN_CUSTODIAN", "MISSING_IN_INTERNAL", "DUPLICATE"):
        return "HIGH"
    if break_type == "SETTLEMENT_DELAY" or abs_diff >= Decimal("100"):
        return "MEDIUM"
    return "LOW"


def _within_price_tolerance(
    p_int: Decimal,
    p_cust: Decimal,
    tol_bps: Decimal,
    abs_tol: Decimal,
) -> bool:
    diff = abs(p_int - p_cust)
    if diff <= abs_tol:
        return True
    if p_int == 0:
        return False
    bps_diff = (diff / p_int) * Decimal("10000")
    return bps_diff <= tol_bps


def _make_fingerprint(fund_id: int, break_type: str, ext_id: str, cust_id: int | None, int_id: int | None) -> str:
    raw = f"{fund_id}|{break_type}|{ext_id}|{cust_id or 0}|{int_id or 0}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:40]


def run_reconciliation(
    db: Session,
    *,
    fund: Fund,
    batch_id: str | None = None,
    price_tolerance_bps: Decimal | None = None,
    actor=None,
) -> ReconRun:
    """
    3-pass deterministic Decimal reconciliation engine:
      Pass 1: Sweep duplicate custodian rows per external_trade_id.
      Pass 2: Exact & tolerance match by external_trade_id (classifies PRICE_BREAK, QTY_BREAK, SETTLEMENT_DELAY).
      Pass 3: Orphan sweep (MISSING_IN_CUSTODIAN, MISSING_IN_INTERNAL).
    Idempotent across re-runs via deterministic break fingerprints.
    """
    t0 = time.perf_counter()
    settings = get_settings()
    tol_bps = price_tolerance_bps if price_tolerance_bps is not None else settings.recon_price_tolerance_bps
    abs_tol = settings.recon_abs_price_tolerance

    internal_q = select(
        LedgerEntry.id,
        LedgerEntry.security_id,
        LedgerEntry.external_trade_id,
        LedgerEntry.trade_side,
        LedgerEntry.quantity,
        LedgerEntry.price,
        LedgerEntry.notional,
        LedgerEntry.settle_date,
    ).where(
        LedgerEntry.fund_id == fund.id,
        LedgerEntry.entry_type == "TRADE",
    )
    cust_q = select(
        CustodianTrade.id,
        CustodianTrade.security_id,
        CustodianTrade.external_trade_id,
        CustodianTrade.custodian_ref,
        CustodianTrade.quantity,
        CustodianTrade.price,
        CustodianTrade.notional,
        CustodianTrade.settle_date,
    ).where(CustodianTrade.fund_id == fund.id)
    if batch_id:
        internal_q = internal_q.where(LedgerEntry.batch_id == batch_id)
        cust_q = cust_q.where(CustodianTrade.batch_id == batch_id)

    # Lightweight row tuples avoid SQLAlchemy identity-map bloat and joined-load overhead at 100K+ scale
    internal_rows = db.execute(internal_q).all()
    cust_rows = db.execute(cust_q).all()
    sec_symbols = {s.id: s.symbol for s in db.scalars(select(Security)).all()}
    existing_fingerprints = set(
        db.scalars(select(ReconBreak.fingerprint).where(ReconBreak.fund_id == fund.id)).all()
    )

    internal_by_ext = {r.external_trade_id: r for r in internal_rows}
    cust_by_ext: dict[str, list[Any]] = defaultdict(list)
    for c in cust_rows:
        cust_by_ext[c.external_trade_id].append(c)

    matched = 0
    new_breaks: list[dict[str, Any]] = []
    total_break_notional = Decimal("0.000000")
    run_id = f"RECON-{uuid.uuid4().hex[:12].upper()}"

    def _add_break(
        *,
        break_type: str,
        security_id: int,
        ext_id: str,
        int_row: Any | None,
        cust_row: Any | None,
        notional_diff: Decimal,
        detail: str,
    ) -> None:
        nonlocal total_break_notional
        nd = abs(notional_diff).quantize(Q6, rounding=ROUND_HALF_UP)
        total_break_notional += nd
        fp = _make_fingerprint(
            fund.id,
            break_type,
            ext_id,
            cust_row.id if cust_row else None,
            int_row.id if int_row else None,
        )
        if fp in existing_fingerprints:
            return
        existing_fingerprints.add(fp)
        new_breaks.append(
            {
                "recon_run_id": run_id,
                "fund_id": fund.id,
                "security_id": security_id,
                "fingerprint": fp,
                "break_type": break_type,
                "severity": _classify_severity(nd, break_type),
                "status": "OPEN",
                "internal_entry_id": int_row.id if int_row else None,
                "custodian_trade_id": cust_row.id if cust_row else None,
                "external_trade_id": ext_id,
                "internal_qty": int_row.quantity if int_row else None,
                "custodian_qty": cust_row.quantity if cust_row else None,
                "internal_price": int_row.price if int_row else None,
                "custodian_price": cust_row.price if cust_row else None,
                "internal_settle_date": int_row.settle_date.isoformat() if int_row else None,
                "custodian_settle_date": cust_row.settle_date.isoformat() if cust_row else None,
                "notional_diff": nd,
                "detail": detail,
            }
        )

    # Pass 1 & 2: Inspect every internal trade against custodian group
    seen_cust_ext: set[str] = set()
    break_count_run = 0

    for ext_id, int_row in internal_by_ext.items():
        cust_group = cust_by_ext.get(ext_id, [])
        sym = sec_symbols.get(int_row.security_id, "N/A")
        if not cust_group:
            break_count_run += 1
            _add_break(
                break_type="MISSING_IN_CUSTODIAN",
                security_id=int_row.security_id,
                ext_id=ext_id,
                int_row=int_row,
                cust_row=None,
                notional_diff=int_row.notional,
                detail=f"{sym} {int_row.trade_side} {int_row.quantity} @ {int_row.price} missing in custodian statement",
            )
            continue

        seen_cust_ext.add(ext_id)
        primary = cust_group[0]

        # Pass 1: flag any duplicate custodian records
        if len(cust_group) > 1:
            for dup in cust_group[1:]:
                break_count_run += 1
                _add_break(
                    break_type="DUPLICATE",
                    security_id=dup.security_id,
                    ext_id=ext_id,
                    int_row=int_row,
                    cust_row=dup,
                    notional_diff=dup.notional,
                    detail=f"Duplicate custodian ref {dup.custodian_ref} for {sym} trade {ext_id}",
                )

        # Pass 2: compare qty, price, settlement date
        row_has_break = False
        if int_row.quantity != primary.quantity:
            row_has_break = True
            break_count_run += 1
            qty_diff = primary.quantity - int_row.quantity
            _add_break(
                break_type="QTY_BREAK",
                security_id=int_row.security_id,
                ext_id=ext_id,
                int_row=int_row,
                cust_row=primary,
                notional_diff=qty_diff * int_row.price,
                detail=f"{sym} quantity mismatch: internal={int_row.quantity} vs custodian={primary.quantity} (delta={qty_diff})",
            )

        if not _within_price_tolerance(int_row.price, primary.price, tol_bps, abs_tol):
            row_has_break = True
            break_count_run += 1
            px_diff = primary.price - int_row.price
            bps = ((abs(px_diff) / int_row.price) * Decimal("10000")).quantize(Decimal("0.01"))
            _add_break(
                break_type="PRICE_BREAK",
                security_id=int_row.security_id,
                ext_id=ext_id,
                int_row=int_row,
                cust_row=primary,
                notional_diff=px_diff * int_row.quantity,
                detail=f"{sym} price break of {bps} bps: internal={int_row.price} vs custodian={primary.price}",
            )

        if int_row.settle_date != primary.settle_date:
            row_has_break = True
            break_count_run += 1
            day_delta = (primary.settle_date - int_row.settle_date).days
            _add_break(
                break_type="SETTLEMENT_DELAY",
                security_id=int_row.security_id,
                ext_id=ext_id,
                int_row=int_row,
                cust_row=primary,
                notional_diff=Decimal("0.000000"),
                detail=f"{sym} settlement date drift ({day_delta:+d}d): internal={int_row.settle_date} vs custodian={primary.settle_date}",
            )

        if not row_has_break and len(cust_group) == 1:
            matched += 1

    # Pass 3: Custodian records missing from internal ledger
    for ext_id, cust_group in cust_by_ext.items():
        if ext_id in seen_cust_ext:
            continue
        for c_row in cust_group:
            sym = sec_symbols.get(c_row.security_id, "N/A")
            break_count_run += 1
            _add_break(
                break_type="MISSING_IN_INTERNAL",
                security_id=c_row.security_id,
                ext_id=ext_id,
                int_row=None,
                cust_row=c_row,
                notional_diff=c_row.notional,
                detail=f"{sym} custodian trade {c_row.custodian_ref} ({c_row.quantity} @ {c_row.price}) missing in internal ledger",
            )

    denom = max(len(internal_by_ext) + len([e for e in cust_by_ext if e not in internal_by_ext]), 1)
    match_rate = ((Decimal(matched) / Decimal(denom)) * Decimal("100")).quantize(Q4, rounding=ROUND_HALF_UP)
    duration_ms = int((time.perf_counter() - t0) * 1000)

    recon_run = ReconRun(
        id=run_id,
        fund_id=fund.id,
        batch_id=batch_id,
        total_internal=len(internal_rows),
        total_custodian=len(cust_rows),
        matched_count=matched,
        break_count=break_count_run,
        match_rate_pct=match_rate,
        total_break_notional=total_break_notional.quantize(Q6, rounding=ROUND_HALF_UP),
        price_tolerance_bps=tol_bps,
        duration_ms=duration_ms,
        triggered_by=getattr(actor, "id", None) if actor else None,
    )
    db.add(recon_run)
    db.flush()

    if new_breaks:
        for i in range(0, len(new_breaks), 2000):
            db.bulk_insert_mappings(ReconBreak, new_breaks[i : i + 2000])

    log_audit_event(
        db,
        event_type="RECON_COMPLETED",
        entity_type="RECON_RUN",
        entity_id=run_id,
        actor=actor,
        summary=f"Recon {fund.code}: {match_rate}% match rate, {break_count_run} breaks in {duration_ms}ms",
        payload={
            "fund_code": fund.code,
            "total_internal": len(internal_rows),
            "total_custodian": len(cust_rows),
            "matched": matched,
            "breaks": break_count_run,
            "new_breaks_inserted": len(new_breaks),
            "duration_ms": duration_ms,
        },
    )
    db.commit()
    db.refresh(recon_run)
    return recon_run


def evaluate_precision_recall(
    detected_breaks: list[tuple[str, str]],
    ground_truth: list[dict[str, str]],
) -> dict[str, Any]:
    """Compute exact precision, recall, and F1 against synthetic ground-truth breaks."""
    pred_set = set(detected_breaks)
    truth_set = {(g["external_trade_id"], g["break_type"]) for g in ground_truth}
    tp = len(pred_set & truth_set)
    fp = len(pred_set - truth_set)
    fn = len(truth_set - pred_set)
    precision = tp / (tp + fp) if (tp + fp) else 1.0
    recall = tp / (tp + fn) if (tp + fn) else 1.0
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) else 0.0
    return {
        "true_positives": tp,
        "false_positives": fp,
        "false_negatives": fn,
        "precision": round(precision, 6),
        "recall": round(recall, 6),
        "f1": round(f1, 6),
    }
