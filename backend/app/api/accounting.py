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


@router.get("/admin/payment-operations")
def payment_operations_dashboard(
    _admin_user: User = Depends(_admin),
    db: Session = Depends(get_db),
):
    """Read-only operational view across verified payments, held balances and payout queues."""
    from app.cod_remittance_models import CodRemittance
    from app.payment_models import BankTransferSubmission
    from app.wallet_models import SellerPayoutRequest, SellerWalletAccount

    ledger_totals = db.execute(select(
        func.coalesce(func.sum(MarketplaceLedgerEntry.gross_amount_idr), 0),
        func.coalesce(func.sum(MarketplaceLedgerEntry.marketplace_fee_idr), 0),
        func.coalesce(func.sum(MarketplaceLedgerEntry.seller_net_idr), 0),
    )).one()
    held_totals = db.execute(select(
        func.count(MarketplaceLedgerEntry.id),
        func.coalesce(func.sum(MarketplaceLedgerEntry.gross_amount_idr), 0),
        func.coalesce(func.sum(MarketplaceLedgerEntry.marketplace_fee_idr), 0),
        func.coalesce(func.sum(MarketplaceLedgerEntry.seller_net_idr), 0),
    ).where(MarketplaceLedgerEntry.settlement_status == "held")).one()
    released_totals = db.execute(select(
        func.count(MarketplaceLedgerEntry.id),
        func.coalesce(func.sum(MarketplaceLedgerEntry.seller_net_idr), 0),
    ).where(MarketplaceLedgerEntry.settlement_status == "released")).one()

    wallet_totals = db.execute(select(
        func.coalesce(func.sum(SellerWalletAccount.pending_balance_idr), 0),
        func.coalesce(func.sum(SellerWalletAccount.available_balance_idr), 0),
        func.coalesce(func.sum(SellerWalletAccount.reserved_balance_idr), 0),
        func.coalesce(func.sum(SellerWalletAccount.recovery_due_balance_idr), 0),
    )).one()

    payout_rows = db.execute(select(
        SellerPayoutRequest.status,
        func.count(SellerPayoutRequest.id),
        func.coalesce(func.sum(SellerPayoutRequest.amount_idr), 0),
    ).group_by(SellerPayoutRequest.status)).all()
    payout_queue = {
        status: {"count": count, "amount_idr": amount}
        for status, count, amount in payout_rows
    }

    bank_transfer_pending = db.execute(select(
        func.count(BankTransferSubmission.id),
        func.coalesce(func.sum(BankTransferSubmission.amount_idr), 0),
    ).where(BankTransferSubmission.status == "pending_review")).one()
    cod_pending = db.execute(select(
        func.count(CodRemittance.id),
        func.coalesce(func.sum(CodRemittance.amount_idr), 0),
    ).where(CodRemittance.status == "pending_review")).one()

    payment_rows = db.execute(select(
        MarketplaceLedgerEntry.payment_method,
        func.count(MarketplaceLedgerEntry.id),
        func.coalesce(func.sum(MarketplaceLedgerEntry.gross_amount_idr), 0),
    ).group_by(MarketplaceLedgerEntry.payment_method)).all()

    return {
        "currency": "IDR",
        "provider": "midtrans",
        "settlement_model": "held_until_paid_and_completed",
        "external_escrow_enabled": False,
        "ledger": {
            "gross_sales_idr": ledger_totals[0],
            "marketplace_fee_idr": ledger_totals[1],
            "seller_net_idr": ledger_totals[2],
            "held": {
                "entry_count": held_totals[0],
                "gross_amount_idr": held_totals[1],
                "marketplace_fee_idr": held_totals[2],
                "seller_net_idr": held_totals[3],
            },
            "released": {
                "entry_count": released_totals[0],
                "seller_net_idr": released_totals[1],
            },
        },
        "seller_wallets": {
            "pending_balance_idr": wallet_totals[0],
            "available_balance_idr": wallet_totals[1],
            "reserved_balance_idr": wallet_totals[2],
            "recovery_due_balance_idr": wallet_totals[3],
        },
        "payout_queue": payout_queue,
        "manual_review": {
            "bank_transfer": {
                "pending_count": bank_transfer_pending[0],
                "pending_amount_idr": bank_transfer_pending[1],
            },
            "cod_remittance": {
                "pending_count": cod_pending[0],
                "pending_amount_idr": cod_pending[1],
            },
        },
        "sales_by_payment_method": {
            method: {"entry_count": count, "gross_amount_idr": amount}
            for method, count, amount in payment_rows
        },
        "notes": [
            "Held and wallet balances are internal accounting records, not proof of segregated escrow funds.",
            "Approved payouts remain pending provider execution until verified disbursement is recorded.",
        ],
    }
