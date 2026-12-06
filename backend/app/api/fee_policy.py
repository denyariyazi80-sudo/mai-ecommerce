from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db import get_db
from app.dependencies import get_current_user
from app.fee_models import MarketplaceFeePolicy
from app.fee_schemas import (
    FeePolicyResponse,
    FeePolicyUpdate,
    FeePreviewRequest,
    FeePreviewResponse,
)
from app.models import User

router = APIRouter(tags=["marketplace fee policy"])
DEFAULT_FEE_RATE_BPS = 100
WITHDRAWAL_MINIMUM_IDR = 25_000


def calculate_marketplace_fee(amount_idr: int, fee_rate_bps: int) -> int:
    """Calculate a rounded-to-rupiah fee using basis points (100 bps = 1%)."""
    if amount_idr < 0:
        raise ValueError("amount_idr cannot be negative")
    if not 0 <= fee_rate_bps <= 1000:
        raise ValueError("fee_rate_bps must be between 0 and 1000")
    return (amount_idr * fee_rate_bps + 5_000) // 10_000


def _current_policy(db: Session) -> tuple[int, bool]:
    policy = db.get(MarketplaceFeePolicy, 1)
    if policy is None:
        return DEFAULT_FEE_RATE_BPS, True
    return policy.fee_rate_bps, policy.is_active


def _response(rate_bps: int, active: bool) -> dict:
    return {
        "fee_rate_bps": rate_bps,
        "fee_percent": rate_bps / 100,
        "is_active": active,
        "withdrawal_minimum_idr": WITHDRAWAL_MINIMUM_IDR,
        "payout_anytime": True,
    }


def require_admin(current_user: User = Depends(get_current_user)) -> User:
    if current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Administrator access is required")
    return current_user


@router.get("/fee-policy", response_model=FeePolicyResponse)
def get_fee_policy(db: Session = Depends(get_db)):
    rate_bps, active = _current_policy(db)
    return _response(rate_bps, active)


@router.put("/admin/fee-policy", response_model=FeePolicyResponse)
def update_fee_policy(
    payload: FeePolicyUpdate,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    policy = db.get(MarketplaceFeePolicy, 1)
    if policy is None:
        policy = MarketplaceFeePolicy(id=1)
        db.add(policy)
    policy.fee_rate_bps = payload.fee_rate_bps
    policy.is_active = payload.is_active
    policy.updated_by_user_id = admin.id
    db.commit()
    db.refresh(policy)
    return _response(policy.fee_rate_bps, policy.is_active)


@router.post("/fee-policy/preview", response_model=FeePreviewResponse)
def preview_fee(payload: FeePreviewRequest, db: Session = Depends(get_db)):
    rate_bps, active = _current_policy(db)
    applied_rate = rate_bps if active else 0
    fee = calculate_marketplace_fee(payload.merchandise_subtotal_idr, applied_rate)
    return {
        "merchandise_subtotal_idr": payload.merchandise_subtotal_idr,
        "marketplace_fee_idr": fee,
        "seller_net_before_other_costs_idr": payload.merchandise_subtotal_idr - fee,
        "fee_rate_bps": applied_rate,
        "fee_percent": applied_rate / 100,
    }
