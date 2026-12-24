from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.security import get_current_user
from app.models.ledger import Fund, User
from app.schemas.risk import ComplianceAlertItem, RiskSnapshotResponse
from app.services.compliance_engine import evaluate_compliance_rules
from app.services.risk_engine import compute_fund_risk_snapshot

router = APIRouter(prefix="/risk", tags=["risk"])


@router.get("/{fund_code}", response_model=RiskSnapshotResponse)
def get_fund_risk(
    fund_code: str,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    fund = db.scalar(select(Fund).where(Fund.code == fund_code.upper()))
    if not fund:
        raise HTTPException(status_code=404, detail=f"Fund '{fund_code}' not found")

    snapshot = compute_fund_risk_snapshot(db, fund)
    alerts = evaluate_compliance_rules(db, fund=fund, risk_snapshot=snapshot)
    return RiskSnapshotResponse(
        **snapshot,
        compliance_alerts=[ComplianceAlertItem.model_validate(a) for a in alerts],
    )
