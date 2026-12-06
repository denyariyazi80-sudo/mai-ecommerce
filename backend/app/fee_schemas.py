from pydantic import BaseModel, Field


class FeePolicyUpdate(BaseModel):
    fee_rate_bps: int = Field(ge=0, le=1000)
    is_active: bool = True


class FeePolicyResponse(BaseModel):
    fee_rate_bps: int
    fee_percent: float
    is_active: bool
    withdrawal_minimum_idr: int = 25_000
    payout_anytime: bool = True


class FeePreviewRequest(BaseModel):
    merchandise_subtotal_idr: int = Field(gt=0, le=1_000_000_000)


class FeePreviewResponse(BaseModel):
    merchandise_subtotal_idr: int
    marketplace_fee_idr: int
    seller_net_before_other_costs_idr: int
    fee_rate_bps: int
    fee_percent: float
