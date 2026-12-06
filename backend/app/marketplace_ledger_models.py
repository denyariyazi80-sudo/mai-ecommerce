from datetime import datetime, timezone

from sqlalchemy import DateTime, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class MarketplaceLedgerEntry(Base):
    __tablename__ = "marketplace_ledger_entries"
    __table_args__ = (UniqueConstraint("idempotency_key", name="uq_marketplace_ledger_idempotency"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id"), index=True, nullable=False)
    seller_order_id: Mapped[int] = mapped_column(ForeignKey("seller_orders.id"), index=True, nullable=False)
    seller_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True, nullable=False)
    payment_method: Mapped[str] = mapped_column(String(30), nullable=False)
    gross_amount_idr: Mapped[int] = mapped_column(Integer, nullable=False)
    marketplace_fee_idr: Mapped[int] = mapped_column(Integer, nullable=False)
    seller_net_idr: Mapped[int] = mapped_column(Integer, nullable=False)
    settlement_status: Mapped[str] = mapped_column(String(24), nullable=False, default="held")
    idempotency_key: Mapped[str] = mapped_column(String(140), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    released_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
