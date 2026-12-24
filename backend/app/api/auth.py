from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.db import get_db
from app.core.security import (
    create_access_token,
    get_current_user,
    verify_password,
)
from app.models.ledger import User
from app.schemas.auth import DemoAccountInfo, LoginRequest, TokenResponse, UserResponse
from app.services.audit import log_audit_event
from app.services.seed import DEMO_USERS

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    email = payload.email.strip().lower()
    user = db.scalar(select(User).where(User.email == email))
    if not user or not user.is_active or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )
    token = create_access_token(
        subject=str(user.id),
        email=user.email,
        role=user.role,
        full_name=user.full_name,
    )
    log_audit_event(
        db,
        event_type="USER_LOGIN",
        entity_type="USER",
        entity_id=user.id,
        actor=user,
        summary=f"Authenticated session issued for {user.email} ({user.role})",
    )
    db.commit()
    return TokenResponse(access_token=token, user=UserResponse.model_validate(user))


@router.get("/me", response_model=UserResponse)
def read_me(user: User = Depends(get_current_user)):
    return UserResponse.model_validate(user)


@router.get("/demo-accounts", response_model=list[DemoAccountInfo])
def list_demo_accounts():
    settings = get_settings()
    if not settings.demo_mode:
        return []
    return [
        DemoAccountInfo(email=email, full_name=name, password=pwd, role=role)
        for email, name, pwd, role in DEMO_USERS
    ]
