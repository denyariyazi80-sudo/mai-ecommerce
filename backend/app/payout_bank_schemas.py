from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class SellerPayoutBankAccountCreate(BaseModel):
    bank_code: str = Field(min_length=2, max_length=20, pattern=r"^[A-Za-z0-9_-]+$")
    bank_name: str = Field(min_length=2, max_length=80)
    account_holder_name: str = Field(min_length=2, max_length=120)
    account_number: str = Field(min_length=6, max_length=30, pattern=r"^[0-9]+$")


class SellerPayoutBankAccountResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    bank_code: str
    bank_name: str
    account_holder_name: str
    masked_account_number: str
    verification_status: str
    verification_note: str | None = None
    created_at: datetime
    updated_at: datetime
    reviewed_at: datetime | None = None


class PayoutBankReviewRequest(BaseModel):
    note: str | None = Field(default=None, max_length=500)
