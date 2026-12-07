from datetime import datetime, timezone

from sqlalchemy import DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class BuyerRewardCashout(Base):
    __tablename__ = "buyer_reward_cashouts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True, nullable=False)
    points_spent: Mapped[int] = mapped_column(Integer, nullable=False)
    gross_amount_idr: Mapped[int] = mapped_column(Integer, nullable=False)
    transfer_fee_idr: Mapped[int] = mapped_column(Integer, nullable=False)
    net_amount_idr: Mapped[int] = mapped_column(Integer, nullable=False)
    bank_name: Mapped[str] = mapped_column(String(100), nullable=False)
    account_holder_name: Mapped[str] = mapped_column(String(120), nullable=False)
    account_number_encrypted: Mapped[str] = mapped_column(String(1000), nullable=False)
    account_number_last4: Mapped[str] = mapped_column(String(4), nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="pending")
    admin_note: Mapped[str] = mapped_column(String(500), nullable=False, default="")
    transfer_reference: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    reviewed_by_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))
