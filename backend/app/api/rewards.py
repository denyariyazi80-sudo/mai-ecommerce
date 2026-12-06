from sqlalchemy import func, select
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db import get_db
from app.dependencies import get_current_user
from app.models import User
from app.reward_models import BuyerPointLedgerEntry

router = APIRouter(prefix="/rewards", tags=["buyer rewards"])

@router.get("/me")
def my_rewards(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    balance = db.scalar(select(func.coalesce(func.sum(BuyerPointLedgerEntry.points), 0)).where(BuyerPointLedgerEntry.user_id == user.id)) or 0
    entries = db.scalars(
        select(BuyerPointLedgerEntry)
        .where(BuyerPointLedgerEntry.user_id == user.id)
        .order_by(BuyerPointLedgerEntry.created_at.desc(), BuyerPointLedgerEntry.id.desc())
        .limit(50)
    ).all()
    return {
        "balance_points": int(balance),
        "earning_rule": "1 point per Rp1.000 of eligible completed and paid order value",
        "entries": [{
            "id": item.id, "points": item.points, "entry_type": item.entry_type,
            "source_type": item.source_type, "source_id": item.source_id,
            "description": item.description, "created_at": item.created_at.isoformat(),
        } for item in entries],
    }
