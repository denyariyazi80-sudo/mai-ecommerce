from typing import Literal
from pydantic import BaseModel, Field


class SupportTicketCreate(BaseModel):
    category: Literal["account", "product", "order", "payment", "shipping", "seller", "other"]
    subject: str = Field(min_length=5, max_length=160)
    message: str = Field(min_length=10, max_length=5000)


class SupportMessageCreate(BaseModel):
    message: str = Field(min_length=1, max_length=5000)


class SupportStatusUpdate(BaseModel):
    status: Literal["open", "in_progress", "waiting_user", "resolved", "closed"]
    priority: Literal["low", "normal", "high", "urgent"] | None = None
