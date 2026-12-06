from pydantic import BaseModel, Field


class BankTransferSubmissionCreate(BaseModel):
    amount_idr: int = Field(gt=0, le=1_000_000_000)
    payer_name: str = Field(min_length=2, max_length=120)
    transfer_reference: str = Field(min_length=5, max_length=80)


class BankTransferReview(BaseModel):
    action: str = Field(pattern=r"^(verify|reject)$")
    note: str = Field(default="", max_length=500)


class BankTransferSubmissionResponse(BaseModel):
    id: int
    order_number: str
    amount_idr: int
    payer_name: str
    transfer_reference: str
    status: str
    review_note: str
    created_at: str
    reviewed_at: str | None = None
