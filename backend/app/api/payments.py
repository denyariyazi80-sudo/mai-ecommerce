from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.db import get_db
from app.dependencies import get_current_user
from app.models import Order, User
from app.payment_models import BankTransferSubmission
from app.payment_schemas import BankTransferReview, BankTransferSubmissionCreate
from app.accounting import record_verified_order_payment
from app.affiliate_commissions import mark_order_commissions_paid

router = APIRouter(tags=["bank transfer review"])


def _response(item: BankTransferSubmission, order: Order) -> dict:
    return {
        "id": item.id, "order_number": order.order_number,
        "amount_idr": item.amount_idr, "payer_name": item.payer_name,
        "transfer_reference": item.transfer_reference, "status": item.status,
        "review_note": item.review_note, "created_at": item.created_at.isoformat(),
        "reviewed_at": item.reviewed_at.isoformat() if item.reviewed_at else None,
    }


@router.get("/orders/{order_number}/payment-submission")
def get_my_payment_submission(order_number: str, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    order = db.scalar(select(Order).where(Order.order_number == order_number, Order.user_id == current_user.id))
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    item = db.scalar(select(BankTransferSubmission).where(BankTransferSubmission.order_id == order.id))
    return _response(item, order) if item else None


@router.post("/orders/{order_number}/payment-submission", status_code=201)
def submit_bank_transfer(order_number: str, payload: BankTransferSubmissionCreate, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    order = db.scalar(select(Order).where(Order.order_number == order_number, Order.user_id == current_user.id))
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    if order.payment_method != "bank_transfer":
        raise HTTPException(status_code=409, detail="Manual transfer confirmation is only available for bank transfer orders")
    if order.status != "pending" or order.payment_status != "unpaid":
        raise HTTPException(status_code=409, detail="This order is not awaiting payment")
    if payload.amount_idr != order.total_amount_idr:
        raise HTTPException(status_code=422, detail="Transfer amount must exactly match the order total")
    item = db.scalar(select(BankTransferSubmission).where(BankTransferSubmission.order_id == order.id))
    if item and item.status != "rejected":
        raise HTTPException(status_code=409, detail="A transfer submission already exists for this order")
    if item:
        item.amount_idr = payload.amount_idr
        item.payer_name = payload.payer_name.strip()
        item.transfer_reference = payload.transfer_reference.strip()
        item.status = "pending_review"
        item.reviewed_by_user_id = None
        item.review_note = ""
        item.reviewed_at = None
    else:
        item = BankTransferSubmission(
            order_id=order.id, buyer_user_id=current_user.id, amount_idr=payload.amount_idr,
            payer_name=payload.payer_name.strip(), transfer_reference=payload.transfer_reference.strip(),
            status="pending_review",
        )
        db.add(item)
    db.commit()
    db.refresh(item)
    return _response(item, order)


def require_admin(current_user: User = Depends(get_current_user)) -> User:
    if current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Administrator access is required")
    return current_user


@router.get("/admin/payment-submissions")
def list_bank_transfer_submissions(submission_status: str = "pending_review", _admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    if submission_status not in {"pending_review", "verified", "rejected"}:
        raise HTTPException(status_code=422, detail="Invalid submission status")
    rows = db.execute(
        select(BankTransferSubmission, Order)
        .join(Order, Order.id == BankTransferSubmission.order_id)
        .where(BankTransferSubmission.status == submission_status)
        .order_by(BankTransferSubmission.created_at.asc())
        .limit(100)
    ).all()
    return [_response(item, order) | {"buyer_user_id": item.buyer_user_id} for item, order in rows]


@router.post("/admin/payment-submissions/{submission_id}/review")
def review_bank_transfer_submission(submission_id: int, payload: BankTransferReview, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    item = db.get(BankTransferSubmission, submission_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Payment submission not found")
    if item.status != "pending_review":
        raise HTTPException(status_code=409, detail="Only pending submissions can be reviewed")
    order = db.get(Order, item.order_id)
    if order is None or order.payment_method != "bank_transfer":
        raise HTTPException(status_code=409, detail="Associated bank transfer order is unavailable")
    next_status = "verified" if payload.action == "verify" else "rejected"
    claimed = db.execute(
        update(BankTransferSubmission)
        .where(BankTransferSubmission.id == item.id, BankTransferSubmission.status == "pending_review")
        .values(
            status=next_status,
            reviewed_by_user_id=admin.id,
            review_note=payload.note.strip(),
            reviewed_at=datetime.now(timezone.utc),
        )
        .execution_options(synchronize_session=False)
    )
    if claimed.rowcount != 1:
        db.rollback()
        raise HTTPException(status_code=409, detail="Payment submission has already been reviewed")
    if payload.action == "verify":
        paid = db.execute(
            update(Order).where(
                Order.id == order.id, Order.payment_status == "unpaid",
                Order.status == "pending", Order.payment_method == "bank_transfer",
            ).values(payment_status="paid").execution_options(synchronize_session=False)
        )
        if paid.rowcount != 1:
            db.rollback()
            raise HTTPException(status_code=409, detail="Order payment is no longer awaiting verification")
    if payload.action == "verify":
        record_verified_order_payment(db, order)
        mark_order_commissions_paid(db, order.id)
    db.commit()
    db.refresh(item)
    db.refresh(order)
    return _response(item, order) | {"payment_status": order.payment_status}
