from pydantic import BaseModel, Field

class RefundRequestCreate(BaseModel):
    reason: str = Field(min_length=10, max_length=1000)

class RefundReview(BaseModel):
    note: str = Field(min_length=3, max_length=500)

class RefundConfirmation(BaseModel):
    refund_reference: str = Field(min_length=4, max_length=120)
    note: str = Field(min_length=3, max_length=500)
