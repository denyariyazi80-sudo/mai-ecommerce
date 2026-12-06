from datetime import datetime, timezone

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class SellerLegalProfile(Base):
    __tablename__ = "seller_legal_profiles"
    __table_args__ = (
        UniqueConstraint("user_id", name="uq_seller_legal_profile_user"),
        UniqueConstraint("nib_number", name="uq_seller_legal_profile_nib"),
        CheckConstraint(
            "legal_status IN ('pending_review', 'verified', 'rejected')",
            name="ck_seller_legal_profile_status",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    nib_number: Mapped[str] = mapped_column(String(13), nullable=False)
    business_entity_type: Mapped[str] = mapped_column(String(30), nullable=False)
    kbli_code: Mapped[str] = mapped_column(String(10), nullable=False)
    business_address: Mapped[str] = mapped_column(String(500), nullable=False)
    legal_status: Mapped[str] = mapped_column(String(20), nullable=False, default="pending_review")
    verification_note: Mapped[str | None] = mapped_column(String(500), nullable=True)
    reviewed_by_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    submitted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
