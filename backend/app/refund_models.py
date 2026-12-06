from datetime import datetime, timezone
from sqlalchemy import DateTime, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column
from app.db import Base

class RefundRequest(Base):
    __tablename__ = "refund_requests"
    __table_args__ = (UniqueConstraint("order_id", name="uq_refund_request_order"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id"), nullable=False, index=True)
    buyer_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    reason: Mapped[str] = mapped_column(String(1000), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending_review")
    admin_note: Mapped[str] = mapped_column(String(500), nullable=False, default="")
    refund_reference: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    reviewed_by_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

class MarketplaceLedgerAdjustment(Base):
    __tablename__ = "marketplace_ledger_adjustments"
    __table_args__ = (UniqueConstraint("idempotency_key", name="uq_marketplace_adjustment_idempotency"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    ledger_entry_id: Mapped[int] = mapped_column(ForeignKey("marketplace_ledger_entries.id"), nullable=False, index=True)
    refund_request_id: Mapped[int] = mapped_column(ForeignKey("refund_requests.id"), nullable=False, index=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id"), nullable=False, index=True)
    seller_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    gross_reversal_idr: Mapped[int] = mapped_column(Integer, nullable=False)
    fee_reversal_idr: Mapped[int] = mapped_column(Integer, nullable=False)
    seller_net_reversal_idr: Mapped[int] = mapped_column(Integer, nullable=False)
    recovery_due_idr: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    idempotency_key: Mapped[str] = mapped_column(String(140), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
