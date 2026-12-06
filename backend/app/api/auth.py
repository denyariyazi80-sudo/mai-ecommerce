from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.dependencies import get_current_user
from app.models import ReferralAttribution, ReferralCode, User
from app.schemas import LoginRequest, RegisterRequest, TokenResponse, UserResponse
from app.security import create_access_token, hash_password, verify_password

router = APIRouter(prefix="/auth", tags=["authentication"])


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    normalized_email = str(payload.email).strip().lower()
    existing = db.scalar(select(User).where(User.email == normalized_email))
    if existing:
        raise HTTPException(status_code=409, detail="Email is already registered")

    referrer_code = None
    if payload.referral_code:
        referrer_code = db.scalar(
            select(ReferralCode).where(
                ReferralCode.code == payload.referral_code.strip().upper(),
                ReferralCode.is_active.is_(True),
            )
        )
        if referrer_code is None:
            raise HTTPException(status_code=422, detail="Referral code is invalid or inactive")

    user = User(
        email=normalized_email,
        full_name=payload.full_name.strip(),
        password_hash=hash_password(payload.password),
        role="buyer",
        status="active",
    )
    db.add(user)
    db.flush()

    own_code = ReferralCode(user_id=user.id, code=f"MAI{uuid4().hex[:10].upper()}")
    db.add(own_code)
    if referrer_code:
        db.add(ReferralAttribution(
            referrer_user_id=referrer_code.user_id,
            referred_user_id=user.id,
            referral_code=referrer_code.code,
        ))
    db.commit()
    db.refresh(user)

    token = create_access_token(str(user.id))
    return TokenResponse(access_token=token, user=UserResponse.model_validate(user))


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    normalized_email = str(payload.email).strip().lower()
    user = db.scalar(select(User).where(User.email == normalized_email))
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Email or password is incorrect")
    if user.status != "active":
        raise HTTPException(status_code=403, detail="Account is not active")

    token = create_access_token(str(user.id))
    return TokenResponse(access_token=token, user=UserResponse.model_validate(user))


@router.get("/me", response_model=UserResponse)
def get_my_profile(current_user: User = Depends(get_current_user)):
    return current_user
