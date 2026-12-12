from datetime import date, datetime, timezone

from sqlalchemy import Date, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class AdvertiserProfile(Base):
    __tablename__ = "advertiser_profiles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), unique=True, index=True, nullable=False)
    business_name: Mapped[str] = mapped_column(String(160), nullable=False)
    contact_name: Mapped[str] = mapped_column(String(120), nullable=False)
    phone: Mapped[str] = mapped_column(String(30), nullable=False)
    website_url: Mapped[str] = mapped_column(String(500), nullable=False, default="")
    tax_number: Mapped[str] = mapped_column(String(40), nullable=False, default="")
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="pending_review", index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))


class AdvertiserCampaign(Base):
    __tablename__ = "advertiser_campaigns"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    advertiser_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True, nullable=False)
    slot_id: Mapped[int] = mapped_column(ForeignKey("ad_slots.id"), index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    creative_url: Mapped[str] = mapped_column(String(1000), nullable=False)
    destination_url: Mapped[str] = mapped_column(String(1000), nullable=False)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    budget_idr: Mapped[int] = mapped_column(Integer, nullable=False)
    payment_order_id: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    payment_status: Mapped[str] = mapped_column(String(24), nullable=False, default="unpaid", index=True)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="pending_payment", index=True)
    admin_note: Mapped[str] = mapped_column(String(500), nullable=False, default="")
    impressions: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    clicks: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    paid_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
