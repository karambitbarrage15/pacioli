from pydantic import BaseModel, Field
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.security import get_current_user
from app.models.ledger import Fund, User
from app.services.copilot import answer_copilot_query

router = APIRouter(prefix="/copilot", tags=["copilot"])


class CopilotQueryRequest(BaseModel):
    fund_code: str = "FT-USCORE"
    question: str = Field(..., min_length=3, max_length=500)


@router.post("/query")
def query_copilot(
    payload: CopilotQueryRequest,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    fund = db.scalar(select(Fund).where(Fund.code == payload.fund_code.upper()))
    if not fund:
        raise HTTPException(status_code=404, detail=f"Fund '{payload.fund_code}' not found")
    return answer_copilot_query(db, fund=fund, question=payload.question)
