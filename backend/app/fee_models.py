from datetime import datetime, timezone

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Integer
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class MarketplaceFeePolicy(Base):
    __tablename__ = "marketplace_fee_policies"
    __table_args__ = (
        CheckConstraint("id = 1", name="ck_marketplace_fee_policy_singleton"),
        CheckConstraint("fee_rate_bps >= 0 AND fee_rate_bps <= 1000", name="ck_marketplace_fee_rate_bps"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    fee_rate_bps: Mapped[int] = mapped_column(Integer, nullable=False, default=100)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    updated_by_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )
