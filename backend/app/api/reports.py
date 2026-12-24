from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.security import get_current_user
from app.models.ledger import Fund, User
from app.services.exporter import build_excel_report, build_pdf_report

router = APIRouter(prefix="/reports", tags=["reports"])


@router.get("/{fund_code}/excel")
def export_excel(
    fund_code: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    fund = db.scalar(select(Fund).where(Fund.code == fund_code.upper()))
    if not fund:
        raise HTTPException(status_code=404, detail=f"Fund '{fund_code}' not found")
    buf = build_excel_report(db, fund, actor=user)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d")
    filename = f"clearline_{fund.code.lower()}_compliance_{stamp}.xlsx"
    return StreamingResponse(
        buf,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/{fund_code}/pdf")
def export_pdf(
    fund_code: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    fund = db.scalar(select(Fund).where(Fund.code == fund_code.upper()))
    if not fund:
        raise HTTPException(status_code=404, detail=f"Fund '{fund_code}' not found")
    buf = build_pdf_report(db, fund, actor=user)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d")
    filename = f"clearline_{fund.code.lower()}_executive_{stamp}.pdf"
    return StreamingResponse(
        buf,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
