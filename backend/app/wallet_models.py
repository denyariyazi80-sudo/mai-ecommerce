from datetime import datetime, timezone

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class SellerWalletAccount(Base):
    __tablename__ = "seller_wallet_accounts"
    __table_args__ = (
        UniqueConstraint("user_id", name="uq_seller_wallet_user"),
        CheckConstraint("available_balance_idr >= 0", name="ck_wallet_available_nonnegative"),
        CheckConstraint("pending_balance_idr >= 0", name="ck_wallet_pending_nonnegative"),
        CheckConstraint("reserved_balance_idr >= 0", name="ck_wallet_reserved_nonnegative"),
        CheckConstraint("recovery_due_balance_idr >= 0", name="ck_wallet_recovery_due_nonnegative"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    available_balance_idr: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    pending_balance_idr: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    reserved_balance_idr: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    recovery_due_balance_idr: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )


class SellerWalletLedgerEntry(Base):
    __tablename__ = "seller_wallet_ledger"
    __table_args__ = (
        UniqueConstraint("idempotency_key", name="uq_wallet_ledger_idempotency_key"),
        CheckConstraint("amount_idr != 0", name="ck_wallet_ledger_nonzero_amount"),
        CheckConstraint(
            "balance_bucket IN ('available', 'pending', 'reserved')",
            name="ck_wallet_ledger_bucket",
        ),
        CheckConstraint(
            "entry_type IN ('sale_pending', 'sale_available', 'payout_hold', 'payout_release', 'marketplace_fee', 'refund', 'adjustment')",
            name="ck_wallet_ledger_entry_type",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    wallet_account_id: Mapped[int] = mapped_column(
        ForeignKey("seller_wallet_accounts.id"), nullable=False, index=True
    )
    seller_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    entry_type: Mapped[str] = mapped_column(String(30), nullable=False)
    balance_bucket: Mapped[str] = mapped_column(String(20), nullable=False)
    amount_idr: Mapped[int] = mapped_column(Integer, nullable=False)
    source_type: Mapped[str] = mapped_column(String(40), nullable=False)
    source_id: Mapped[str] = mapped_column(String(100), nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(140), nullable=False)
    description: Mapped[str] = mapped_column(String(500), nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )


class SellerPayoutRequest(Base):
    __tablename__ = "seller_payout_requests"
    __table_args__ = (
        UniqueConstraint("idempotency_key", name="uq_seller_payout_idempotency_key"),
        CheckConstraint("amount_idr >= 25000", name="ck_payout_minimum_amount"),
        CheckConstraint(
            "status IN ('pending_review', 'approved_pending_provider', 'rejected')",
            name="ck_payout_request_status",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    seller_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    bank_account_id: Mapped[int] = mapped_column(
        ForeignKey("seller_payout_bank_accounts.id"), nullable=False
    )
    amount_idr: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="pending_review")
    idempotency_key: Mapped[str] = mapped_column(String(140), nullable=False)
    seller_note: Mapped[str | None] = mapped_column(String(500), nullable=True)
    admin_note: Mapped[str | None] = mapped_column(String(500), nullable=True)
    reviewed_by_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
