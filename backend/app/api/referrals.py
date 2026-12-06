from uuid import uuid4

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db import get_db
from app.dependencies import get_current_user
from app.models import ReferralAttribution, ReferralCode, User
from app.schemas import ReferralAttributionResponse, ReferralProfileResponse

router = APIRouter(prefix="/referrals", tags=["affiliate and referrals"])


@router.get("/me", response_model=ReferralProfileResponse)
def get_referral_profile(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    code = db.scalar(select(ReferralCode).where(ReferralCode.user_id == current_user.id))
    if code is None:
        code = ReferralCode(user_id=current_user.id, code=f"MAI{uuid4().hex[:10].upper()}")
        db.add(code)
        db.commit()
        db.refresh(code)
    count = db.scalar(
        select(func.count(ReferralAttribution.id)).where(ReferralAttribution.referrer_user_id == current_user.id)
    ) or 0
    return ReferralProfileResponse(code=code.code, is_active=code.is_active, referral_count=count)


@router.get("/me/referrals", response_model=list[ReferralAttributionResponse])
def list_my_referrals(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.execute(
        select(ReferralAttribution, User)
        .join(User, User.id == ReferralAttribution.referred_user_id)
        .where(ReferralAttribution.referrer_user_id == current_user.id)
        .order_by(ReferralAttribution.created_at.desc())
    ).all()
    return [
        ReferralAttributionResponse(
            referred_user_id=user.id,
            referred_name=user.full_name,
            created_at=attribution.created_at.isoformat(),
        )
        for attribution, user in rows
    ]
