from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select, update
from sqlalchemy.orm import Session
from app.db import get_db
from app.dependencies import get_current_user
from app.models import Order, OrderItem, OrderStatusHistory, Product, SellerOrder, User
from app.refund_models import RefundRequest, MarketplaceLedgerAdjustment
from app.affiliate_commissions import reverse_order_commissions
from app.refund_schemas import RefundRequestCreate, RefundReview, RefundConfirmation
from app.marketplace_ledger_models import MarketplaceLedgerEntry
from app.wallet_models import SellerWalletAccount, SellerWalletLedgerEntry
from app.reward_models import BuyerPointLedgerEntry

router = APIRouter(tags=["refunds and returns"])

def _admin(user: User):
    if user.role != "admin":
        raise HTTPException(status_code=403, detail="Administrator access is required")

def _view(item: RefundRequest, order: Order):
    return {"id": item.id, "order_number": order.order_number, "amount_idr": order.total_amount_idr,
            "reason": item.reason, "status": item.status, "admin_note": item.admin_note,
            "refund_reference": item.refund_reference, "created_at": item.created_at,
            "reviewed_at": item.reviewed_at}

@router.post("/orders/{order_number}/refund-requests", status_code=status.HTTP_201_CREATED)
def create_refund_request(order_number: str, payload: RefundRequestCreate,
                          user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    order = db.scalar(select(Order).where(Order.order_number == order_number, Order.user_id == user.id))
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    if order.payment_status != "paid" or order.status in {"cancelled", "refunded"}:
        raise HTTPException(status_code=409, detail="Only paid, non-cancelled orders can request a refund")
    existing = db.scalar(select(RefundRequest).where(RefundRequest.order_id == order.id))
    if existing:
        raise HTTPException(status_code=409, detail="A refund request already exists for this order")
    item = RefundRequest(order_id=order.id, buyer_user_id=user.id, reason=payload.reason)
    db.add(item)
    db.commit()
    db.refresh(item)
    return _view(item, order)

@router.get("/orders/{order_number}/refund-requests")
def get_my_refund_request(order_number: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    order = db.scalar(select(Order).where(Order.order_number == order_number, Order.user_id == user.id))
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    item = db.scalar(select(RefundRequest).where(RefundRequest.order_id == order.id))
    return _view(item, order) if item else None

@router.get("/admin/refund-requests")
def list_refund_requests(request_status: str = "pending_review", admin: User = Depends(get_current_user),
                         db: Session = Depends(get_db)):
    _admin(admin)
    allowed = {"pending_review", "approved_pending_provider", "rejected", "refunded"}
    if request_status not in allowed:
        raise HTTPException(status_code=422, detail="Invalid refund request status")
    items = db.scalars(select(RefundRequest).where(RefundRequest.status == request_status)
                       .order_by(RefundRequest.created_at.asc())).all()
    return [_view(item, db.get(Order, item.order_id)) for item in items]

@router.post("/admin/refund-requests/{request_id}/approve")
def approve_refund(request_id: int, payload: RefundReview, admin: User = Depends(get_current_user),
                   db: Session = Depends(get_db)):
    _admin(admin)
    item = db.get(RefundRequest, request_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Refund request not found")
    claimed = db.execute(update(RefundRequest).where(RefundRequest.id == request_id,
        RefundRequest.status == "pending_review").values(status="approved_pending_provider",
        admin_note=payload.note, reviewed_by_user_id=admin.id, reviewed_at=datetime.now(timezone.utc)))
    if claimed.rowcount != 1:
        db.rollback()
        raise HTTPException(status_code=409, detail="Refund request is no longer pending")
    db.commit()
    db.refresh(item)
    return _view(item, db.get(Order, item.order_id))

@router.post("/admin/refund-requests/{request_id}/reject")
def reject_refund(request_id: int, payload: RefundReview, admin: User = Depends(get_current_user),
                  db: Session = Depends(get_db)):
    _admin(admin)
    item = db.get(RefundRequest, request_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Refund request not found")
    claimed = db.execute(update(RefundRequest).where(RefundRequest.id == request_id,
        RefundRequest.status == "pending_review").values(status="rejected", admin_note=payload.note,
        reviewed_by_user_id=admin.id, reviewed_at=datetime.now(timezone.utc)))
    if claimed.rowcount != 1:
        db.rollback()
        raise HTTPException(status_code=409, detail="Refund request is no longer pending")
    db.commit()
    db.refresh(item)
    return _view(item, db.get(Order, item.order_id))

@router.post("/admin/refund-requests/{request_id}/confirm-refunded")
def confirm_refunded(request_id: int, payload: RefundConfirmation, admin: User = Depends(get_current_user),
                     db: Session = Depends(get_db)):
    _admin(admin)
    item = db.get(RefundRequest, request_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Refund request not found")
    order = db.get(Order, item.order_id)
    claimed = db.execute(update(RefundRequest).where(RefundRequest.id == request_id,
        RefundRequest.status == "approved_pending_provider").values(status="refunded",
        refund_reference=payload.refund_reference, admin_note=payload.note,
        reviewed_by_user_id=admin.id, reviewed_at=datetime.now(timezone.utc)))
    if claimed.rowcount != 1:
        db.rollback()
        raise HTTPException(status_code=409, detail="Only approved refunds can be confirmed once")
    previous_order_status = order.status
    entries = db.scalars(select(MarketplaceLedgerEntry).where(MarketplaceLedgerEntry.order_id == order.id)).all()
    for entry in entries:
        if db.scalar(select(MarketplaceLedgerAdjustment).where(
            MarketplaceLedgerAdjustment.ledger_entry_id == entry.id)) is not None:
            db.rollback()
            raise HTTPException(status_code=409, detail="Ledger reversal already exists")
        wallet = db.scalar(select(SellerWalletAccount).where(SellerWalletAccount.user_id == entry.seller_user_id))
        if wallet is None:
            db.rollback()
            raise HTTPException(status_code=409, detail="Seller wallet missing")
        recovery = 0
        if entry.settlement_status == "held":
            # A previous refund recovery may already have been offset against this
            # sale when its proceeds were first credited. Only the remainder is
            # still in pending; restore the offset as a new recovery obligation.
            recovery_offset_row = db.scalar(select(SellerWalletLedgerEntry).where(
                SellerWalletLedgerEntry.idempotency_key == f"recovery-offset-{entry.seller_order_id}"
            ))
            recovery_offset = abs(recovery_offset_row.amount_idr) if recovery_offset_row else 0
            held_amount = max(0, entry.seller_net_idr - recovery_offset)
            if wallet.pending_balance_idr < held_amount:
                db.rollback()
                raise HTTPException(status_code=409, detail="Held seller balance is insufficient for reversal")
            wallet.pending_balance_idr -= held_amount
            if recovery_offset:
                wallet.recovery_due_balance_idr += recovery_offset
                recovery = recovery_offset
            bucket = "pending"
            amount = -held_amount
        else:
            wallet.recovery_due_balance_idr += entry.seller_net_idr
            recovery = entry.seller_net_idr
            bucket = "available"
            amount = -entry.seller_net_idr
        db.add(SellerWalletLedgerEntry(wallet_account_id=wallet.id, seller_user_id=entry.seller_user_id,
            entry_type="refund", balance_bucket=bucket, amount_idr=amount, source_type="refund_request",
            source_id=str(item.id), idempotency_key=f"refund-wallet-{item.id}-{entry.id}",
            description="Pembalikan hasil penjualan akibat refund pembeli"))
        db.add(MarketplaceLedgerAdjustment(ledger_entry_id=entry.id, refund_request_id=item.id,
            order_id=order.id, seller_user_id=entry.seller_user_id,
            gross_reversal_idr=-entry.gross_amount_idr, fee_reversal_idr=-entry.marketplace_fee_idr,
            seller_net_reversal_idr=-entry.seller_net_idr, recovery_due_idr=recovery,
            idempotency_key=f"refund-ledger-{item.id}-{entry.id}"))
        entry.settlement_status = "reversed"
    order.payment_status = "refunded"
    reverse_order_commissions(db, order.id)
    earned_points = db.scalar(select(BuyerPointLedgerEntry).where(
        BuyerPointLedgerEntry.user_id == order.user_id,
        BuyerPointLedgerEntry.source_type == "completed_order",
        BuyerPointLedgerEntry.source_id == str(order.id),
        BuyerPointLedgerEntry.entry_type == "earned",
    ))
    if earned_points is not None:
        existing_reversal = db.scalar(select(BuyerPointLedgerEntry).where(
            BuyerPointLedgerEntry.user_id == order.user_id,
            BuyerPointLedgerEntry.source_type == "refund_reversal",
            BuyerPointLedgerEntry.source_id == str(item.id),
            BuyerPointLedgerEntry.entry_type == "reversal",
        ))
        if existing_reversal is None:
            db.add(BuyerPointLedgerEntry(
                user_id=order.user_id, points=-earned_points.points,
                entry_type="reversal", source_type="refund_reversal",
                source_id=str(item.id),
                description=f"Pembalikan poin akibat refund pesanan {order.order_number}",
            ))
    seller_orders = db.scalars(select(SellerOrder).where(SellerOrder.order_id == order.id)).all()
    if seller_orders and all(s.status == "pending" for s in seller_orders):
        for seller_order in seller_orders:
            seller_order.status = "cancelled"
        for line in db.scalars(select(OrderItem).where(OrderItem.order_id == order.id)).all():
            db.execute(update(Product).where(Product.id == line.product_id).values(
                stock_quantity=Product.stock_quantity + line.quantity
            ))
        order.status = "cancelled"
    db.add(OrderStatusHistory(order_id=order.id, from_status=previous_order_status, to_status="refunded",
        changed_by_user_id=admin.id, note="Refund dikonfirmasi manual; referensi: " + payload.refund_reference))
    db.commit()
    db.refresh(item)
    return _view(item, order)
