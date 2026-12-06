from datetime import datetime

from pydantic import BaseModel, Field


class SellerWalletResponse(BaseModel):
    available_balance_idr: int
    pending_balance_idr: int
    reserved_balance_idr: int
    recovery_due_balance_idr: int = 0
    withdrawal_minimum_idr: int = 25_000
    payout_available: bool


class WalletLedgerEntryResponse(BaseModel):
    id: int
    entry_type: str
    balance_bucket: str
    amount_idr: int
    source_type: str
    source_id: str
    description: str
    created_at: datetime


class PayoutRequestCreate(BaseModel):
    amount_idr: int = Field(ge=25_000, le=1_000_000_000)
    seller_note: str | None = Field(default=None, max_length=500)


class PayoutRequestResponse(BaseModel):
    id: int
    amount_idr: int
    status: str
    bank_name: str
    masked_account_number: str
    seller_note: str | None = None
    admin_note: str | None = None
    created_at: datetime
    reviewed_at: datetime | None = None


class PayoutRequestReview(BaseModel):
    note: str | None = Field(default=None, max_length=500)
