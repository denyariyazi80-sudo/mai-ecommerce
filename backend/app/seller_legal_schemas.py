from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class SellerLegalProfileUpsert(BaseModel):
    nib_number: str = Field(pattern=r"^\d{13}$", description="13-digit Indonesian Business Identification Number")
    business_entity_type: str = Field(min_length=2, max_length=30)
    kbli_code: str = Field(min_length=5, max_length=10, pattern=r"^\d{5,10}$")
    business_address: str = Field(min_length=10, max_length=500)


class SellerLegalProfileResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    nib_number: str
    business_entity_type: str
    kbli_code: str
    business_address: str
    legal_status: str
    verification_note: str | None = None
    submitted_at: datetime
    reviewed_at: datetime | None = None


class SellerLegalReviewRequest(BaseModel):
    note: str | None = Field(default=None, max_length=500)
