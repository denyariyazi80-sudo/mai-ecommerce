from pydantic import BaseModel, Field, HttpUrl

class AffiliateApply(BaseModel):
    display_name: str = Field(min_length=2, max_length=120)
    channel_url: HttpUrl

class AffiliateLinkCreate(BaseModel):
    product_id: int = Field(gt=0)

class AffiliateReview(BaseModel):
    action: str = Field(pattern="^(approve|reject)$")
    commission_rate_bps: int = Field(default=500, ge=0, le=3000)



class AffiliateCommissionPayoutConfirm(BaseModel):
    payout_reference: str = Field(min_length=4, max_length=120)
