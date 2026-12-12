from datetime import datetime, timezone

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class SellerExperienceReview(Base):
    __tablename__ = "seller_experience_reviews"
    __table_args__ = (
        UniqueConstraint("seller_order_id", "buyer_user_id", name="uq_seller_review_order_buyer"),
        CheckConstraint("rating >= 1 AND rating <= 5", name="ck_seller_review_rating"),
        CheckConstraint("communication_rating >= 1 AND communication_rating <= 5", name="ck_seller_review_communication"),
        CheckConstraint("fulfillment_rating >= 1 AND fulfillment_rating <= 5", name="ck_seller_review_fulfillment"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    seller_order_id: Mapped[int] = mapped_column(ForeignKey("seller_orders.id"), index=True, nullable=False)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id"), index=True, nullable=False)
    store_id: Mapped[int] = mapped_column(ForeignKey("stores.id"), index=True, nullable=False)
    buyer_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True, nullable=False)
    rating: Mapped[int] = mapped_column(Integer, nullable=False)
    communication_rating: Mapped[int] = mapped_column(Integer, nullable=False)
    fulfillment_rating: Mapped[int] = mapped_column(Integer, nullable=False)
    comment: Mapped[str] = mapped_column(Text, nullable=False, default="")
    moderation_status: Mapped[str] = mapped_column(String(20), nullable=False, default="published")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))


class DeliveryExperienceReview(Base):
    __tablename__ = "delivery_experience_reviews"
    __table_args__ = (
        UniqueConstraint("seller_order_id", "buyer_user_id", name="uq_delivery_review_order_buyer"),
        CheckConstraint("rating >= 1 AND rating <= 5", name="ck_delivery_review_rating"),
        CheckConstraint("punctuality_rating >= 1 AND punctuality_rating <= 5", name="ck_delivery_review_punctuality"),
        CheckConstraint("handling_rating >= 1 AND handling_rating <= 5", name="ck_delivery_review_handling"),
        CheckConstraint("courier_attitude_rating >= 1 AND courier_attitude_rating <= 5", name="ck_delivery_review_attitude"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    seller_order_id: Mapped[int] = mapped_column(ForeignKey("seller_orders.id"), index=True, nullable=False)
    buyer_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True, nullable=False)
    courier_name: Mapped[str] = mapped_column(String(80), nullable=False, default="Belum ditentukan")
    rating: Mapped[int] = mapped_column(Integer, nullable=False)
    punctuality_rating: Mapped[int] = mapped_column(Integer, nullable=False)
    handling_rating: Mapped[int] = mapped_column(Integer, nullable=False)
    courier_attitude_rating: Mapped[int] = mapped_column(Integer, nullable=False)
    comment: Mapped[str] = mapped_column(Text, nullable=False, default="")
    moderation_status: Mapped[str] = mapped_column(String(20), nullable=False, default="published")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
