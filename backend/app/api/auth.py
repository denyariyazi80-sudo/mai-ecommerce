from datetime import date
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db import get_db
from app.dependencies import get_current_user
from app.models import ReferralAttribution, ReferralCode, SellerApplication, User
from app.seller_legal_models import SellerLegalProfile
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
        phone=payload.phone.strip(),
        birth_date=payload.birth_date,
        gender=payload.gender,
        password_hash=hash_password(payload.password),
        role="buyer",
        status="active",
    )
    db.add(user)
    db.flush()

    if payload.account_type == "seller":
        application = SellerApplication(
            user_id=user.id,
            business_name=payload.business_name.strip(),
            contact_phone=payload.phone.strip(),
            description="",
            store_name=payload.store_name.strip(),
            product_categories=", ".join(payload.product_categories),
            mall_opt_in=payload.mall_opt_in,
            homepage_ads_opt_in=payload.homepage_ads_opt_in,
            game_promotion_opt_in=payload.game_promotion_opt_in,
            event_interests=", ".join(payload.event_interests),
            status="pending",
        )
        db.add(application)
        db.add(SellerLegalProfile(
            user_id=user.id,
            nib_number=payload.nib_number,
            business_entity_type=payload.business_entity_type,
            kbli_code=payload.kbli_code,
            business_address=payload.business_address,
        ))

    own_code = ReferralCode(user_id=user.id, code=f"MAI{uuid4().hex[:10].upper()}")
    db.add(own_code)
    if referrer_code:
        db.add(ReferralAttribution(
            referrer_user_id=referrer_code.user_id,
            referred_user_id=user.id,
            referral_code=referrer_code.code,
        ))
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        duplicate = db.scalar(select(User).where(User.email == normalized_email))
        if duplicate:
            raise HTTPException(status_code=409, detail="Email is already registered")
        raise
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
