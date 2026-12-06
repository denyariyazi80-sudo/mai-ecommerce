from typing import Literal
from pydantic import BaseModel, Field, HttpUrl

class OrderCaseCreate(BaseModel):
    case_type: Literal["return", "dispute"]
    reason: str = Field(min_length=10, max_length=1200)
    evidence_url: HttpUrl | None = None

class SellerCaseResponse(BaseModel):
    response: str = Field(min_length=10, max_length=1200)

class AdminCaseResolution(BaseModel):
    action: Literal["resolved", "rejected", "need_more_info"]
    note: str = Field(min_length=3, max_length=1000)
