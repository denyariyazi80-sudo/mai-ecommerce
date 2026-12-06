from datetime import datetime, timezone

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class BuyerMission(Base):
    __tablename__ = "buyer_missions"
    __table_args__ = (CheckConstraint("reward_points > 0", name="ck_buyer_mission_reward_positive"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    title: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str] = mapped_column(String(500), nullable=False, default="")
    mission_type: Mapped[str] = mapped_column(String(32), nullable=False)
    reward_points: Mapped[int] = mapped_column(Integer, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))


class BuyerVoucher(Base):
    __tablename__ = "buyer_vouchers"
    __table_args__ = (
        CheckConstraint("points_cost > 0", name="ck_buyer_voucher_points_positive"),
        CheckConstraint("discount_value > 0", name="ck_buyer_voucher_discount_positive"),
        CheckConstraint("stock_quantity >= 0", name="ck_buyer_voucher_stock_nonnegative"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[str] = mapped_column(String(40), unique=True, index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str] = mapped_column(String(500), nullable=False, default="")
    points_cost: Mapped[int] = mapped_column(Integer, nullable=False)
    discount_type: Mapped[str] = mapped_column(String(16), nullable=False, default="fixed")
    discount_value: Mapped[int] = mapped_column(Integer, nullable=False)
    min_spend_idr: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    stock_quantity: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))


class BuyerVoucherRedemption(Base):
    __tablename__ = "buyer_voucher_redemptions"
    __table_args__ = (UniqueConstraint("user_id", "voucher_id", name="uq_buyer_voucher_user"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True, nullable=False)
    voucher_id: Mapped[int] = mapped_column(ForeignKey("buyer_vouchers.id"), index=True, nullable=False)
    redemption_code: Mapped[str] = mapped_column(String(40), unique=True, index=True, nullable=False)
    points_spent: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="issued")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
