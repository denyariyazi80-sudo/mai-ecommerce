from datetime import datetime, timezone
from sqlalchemy import DateTime, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column
from app.db import Base

class AffiliateProfile(Base):
    __tablename__ = "affiliate_profiles"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), unique=True, index=True, nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="pending_review")
    display_name: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    channel_url: Mapped[str] = mapped_column(String(500), nullable=False, default="")
    commission_rate_bps: Mapped[int] = mapped_column(Integer, nullable=False, default=500)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))

class AffiliateProductLink(Base):
    __tablename__ = "affiliate_product_links"
    __table_args__ = (UniqueConstraint("code", name="uq_affiliate_product_link_code"), UniqueConstraint("affiliate_user_id", "product_id", name="uq_affiliate_product_link_owner_product"))
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    affiliate_user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), index=True, nullable=False)
    product_id: Mapped[int] = mapped_column(Integer, ForeignKey("products.id"), index=True, nullable=False)
    code: Mapped[str] = mapped_column(String(32), nullable=False)
    click_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))


class AffiliateCommission(Base):
    __tablename__ = "affiliate_commissions"
    __table_args__ = (UniqueConstraint("order_id", name="uq_affiliate_commission_order"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    order_id: Mapped[int] = mapped_column(Integer, ForeignKey("orders.id"), index=True, nullable=False)
    affiliate_user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), index=True, nullable=False)
    affiliate_link_id: Mapped[int] = mapped_column(Integer, ForeignKey("affiliate_product_links.id"), nullable=False)
    product_id: Mapped[int] = mapped_column(Integer, ForeignKey("products.id"), nullable=False)
    eligible_sales_idr: Mapped[int] = mapped_column(Integer, nullable=False)
    commission_rate_bps: Mapped[int] = mapped_column(Integer, nullable=False)
    commission_amount_idr: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="pending_payment")
    payout_reference: Mapped[str | None] = mapped_column(String(120), nullable=True)
    paid_by_user_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("users.id"), nullable=True)
    paid_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
