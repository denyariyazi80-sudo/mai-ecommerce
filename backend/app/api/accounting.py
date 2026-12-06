from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.marketplace_ledger_models import MarketplaceLedgerEntry
from app.refund_models import MarketplaceLedgerAdjustment
from app.db import get_db
from app.dependencies import get_current_user
from app.models import User

router = APIRouter(tags=["marketplace accounting"])


def _admin(user: User = Depends(get_current_user)) -> User:
    if user.role != "admin":
        raise HTTPException(status_code=403, detail="Administrator access is required")
    return user


@router.get("/admin/marketplace-ledger")
def marketplace_ledger_summary(
    limit: int = 100,
    settlement_status: str = "all",
    _admin_user: User = Depends(_admin),
    db: Session = Depends(get_db),
):
    if limit < 1 or limit > 500:
        raise HTTPException(status_code=422, detail="Limit must be between 1 and 500")
    if settlement_status not in {"all", "held", "released", "reversed"}:
        raise HTTPException(status_code=422, detail="Invalid settlement status")
    totals = db.execute(select(
        func.coalesce(func.sum(MarketplaceLedgerEntry.gross_amount_idr), 0),
        func.coalesce(func.sum(MarketplaceLedgerEntry.marketplace_fee_idr), 0),
        func.coalesce(func.sum(MarketplaceLedgerEntry.seller_net_idr), 0),
    )).one()
    adjustments = db.execute(select(
        func.coalesce(func.sum(MarketplaceLedgerAdjustment.gross_reversal_idr), 0),
        func.coalesce(func.sum(MarketplaceLedgerAdjustment.fee_reversal_idr), 0),
        func.coalesce(func.sum(MarketplaceLedgerAdjustment.seller_net_reversal_idr), 0),
    )).one()
    query = select(MarketplaceLedgerEntry)
    if settlement_status != "all":
        query = query.where(MarketplaceLedgerEntry.settlement_status == settlement_status)
    entries = db.scalars(query.order_by(MarketplaceLedgerEntry.created_at.desc(), MarketplaceLedgerEntry.id.desc()).limit(limit)).all()
    return {
        "totals": {
            "gross_amount_idr": totals[0],
            "marketplace_fee_idr": totals[1],
            "seller_net_idr": totals[2],
            "gross_reversals_idr": adjustments[0],
            "fee_reversals_idr": adjustments[1],
            "seller_net_reversals_idr": adjustments[2],
            "net_gross_after_refunds_idr": totals[0] + adjustments[0],
            "net_fees_after_refunds_idr": totals[1] + adjustments[1],
            "net_seller_proceeds_after_refunds_idr": totals[2] + adjustments[2],
        },
        "entries": [{
            "id": item.id, "order_id": item.order_id,
            "seller_order_id": item.seller_order_id, "seller_user_id": item.seller_user_id,
            "payment_method": item.payment_method,
            "gross_amount_idr": item.gross_amount_idr,
            "marketplace_fee_idr": item.marketplace_fee_idr,
            "seller_net_idr": item.seller_net_idr,
            "settlement_status": item.settlement_status,
            "created_at": item.created_at.isoformat(),
            "released_at": item.released_at.isoformat() if item.released_at else None,
        } for item in entries],
    }
