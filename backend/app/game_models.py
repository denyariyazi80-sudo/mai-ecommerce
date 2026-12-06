from datetime import datetime, timezone
from sqlalchemy import DateTime, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column
from app.db import Base

class BuyerGamePlay(Base):
    __tablename__ = "buyer_game_plays"
    __table_args__ = (UniqueConstraint("user_id", "game_type", "play_date", name="uq_buyer_game_daily_play"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True, nullable=False)
    game_type: Mapped[str] = mapped_column(String(24), nullable=False)
    play_date: Mapped[str] = mapped_column(String(10), nullable=False)
    points_awarded: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    outcome: Mapped[str] = mapped_column(String(80), nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
