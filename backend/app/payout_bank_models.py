from datetime import datetime, timezone

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class SellerPayoutBankAccount(Base):
    __tablename__ = "seller_payout_bank_accounts"
    __table_args__ = (
        UniqueConstraint("user_id", name="uq_seller_payout_bank_user"),
        CheckConstraint(
            "verification_status IN ('pending_review', 'verified', 'rejected')",
            name="ck_seller_payout_bank_status",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    bank_code: Mapped[str] = mapped_column(String(20), nullable=False)
    bank_name: Mapped[str] = mapped_column(String(80), nullable=False)
    account_holder_name: Mapped[str] = mapped_column(String(120), nullable=False)
    account_number_encrypted: Mapped[str] = mapped_column(String(500), nullable=False)
    account_number_last4: Mapped[str] = mapped_column(String(4), nullable=False)
    verification_status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="pending_review"
    )
    verification_note: Mapped[str | None] = mapped_column(String(500), nullable=True)
    reviewed_by_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
