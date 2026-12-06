from datetime import datetime, timezone

from sqlalchemy import DateTime, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class CodRemittance(Base):
    __tablename__ = "cod_remittances"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    seller_order_id: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    order_id: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    store_id: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    seller_user_id: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    amount_idr: Mapped[int] = mapped_column(Integer, nullable=False)
    courier_name: Mapped[str] = mapped_column(String(80), nullable=False)
    courier_reference: Mapped[str] = mapped_column(String(120), nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="pending_review")
    reviewed_by_user_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    review_note: Mapped[str] = mapped_column(String(500), nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
