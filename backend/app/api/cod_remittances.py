from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.db import get_db
from app.dependencies import get_current_user
from app.models import Order, SellerOrder, Store, User
from app.cod_remittance_models import CodRemittance
from app.cod_remittance_schemas import CodRemittanceCreate, CodRemittanceReview
from app.accounting import record_verified_order_payment
from app.affiliate_commissions import mark_order_commissions_paid, release_order_commissions
from app.reward_models import BuyerPointLedgerEntry

router = APIRouter(tags=["COD remittance"])


def _data(item: CodRemittance, order: Order) -> dict:
    return {
        "id": item.id, "seller_order_id": item.seller_order_id,
        "order_number": order.order_number, "store_id": item.store_id,
        "amount_idr": item.amount_idr, "courier_name": item.courier_name,
        "courier_reference": item.courier_reference, "status": item.status,
        "review_note": item.review_note, "created_at": item.created_at.isoformat(),
        "reviewed_at": item.reviewed_at.isoformat() if item.reviewed_at else None,
    }


def _admin(user: User = Depends(get_current_user)) -> User:
    if user.role != "admin":
        raise HTTPException(status_code=403, detail="Administrator access is required")
    return user


def _seller_store(db: Session, user: User) -> Store:
    if user.role != "seller":
        raise HTTPException(status_code=403, detail="Approved seller access is required")
    store = db.scalar(select(Store).where(Store.owner_user_id == user.id))
    if store is None or store.status != "active":
        raise HTTPException(status_code=403, detail="An active seller store is required")
    return store


@router.get("/seller/orders/{seller_order_id}/cod-remittance")
def get_cod_remittance(seller_order_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    store = _seller_store(db, user)
    seller_order = db.get(SellerOrder, seller_order_id)
    if seller_order is None or seller_order.store_id != store.id:
        raise HTTPException(status_code=404, detail="Seller order not found")
    order = db.get(Order, seller_order.order_id)
    if order is None or order.payment_method != "cod":
        raise HTTPException(status_code=409, detail="This is not a COD order")
    item = db.scalar(select(CodRemittance).where(CodRemittance.seller_order_id == seller_order.id).order_by(CodRemittance.id.desc()))
    return _data(item, order) if item else None


@router.post("/seller/orders/{seller_order_id}/cod-remittance", status_code=201)
def submit_cod_remittance(seller_order_id: int, payload: CodRemittanceCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    store = _seller_store(db, user)
    seller_order = db.get(SellerOrder, seller_order_id)
    if seller_order is None or seller_order.store_id != store.id:
        raise HTTPException(status_code=404, detail="Seller order not found")
    order = db.get(Order, seller_order.order_id)
    if order is None or order.payment_method != "cod":
        raise HTTPException(status_code=409, detail="Remittance reporting is only available for COD orders")
    if seller_order.status not in {"shipped", "completed"}:
        raise HTTPException(status_code=409, detail="COD can only be reported after shipment")
    if order.payment_status == "paid":
        raise HTTPException(status_code=409, detail="This order has already been settled")
    existing = db.scalar(select(CodRemittance).where(
        CodRemittance.seller_order_id == seller_order.id,
        CodRemittance.status.in_({"pending_review", "verified"}),
    ))
    if existing:
        raise HTTPException(status_code=409, detail="A pending or verified remittance already exists")
    item = CodRemittance(
        seller_order_id=seller_order.id, order_id=order.id, store_id=store.id,
        seller_user_id=user.id, amount_idr=seller_order.total_amount_idr,
        courier_name=(seller_order.courier_name or "Kurir tidak dicatat")[:80],
        courier_reference=payload.courier_reference.strip(), status="pending_review",
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return _data(item, order)


@router.get("/admin/cod-remittances")
def list_cod_remittances(submission_status: str = "pending_review", _user: User = Depends(_admin), db: Session = Depends(get_db)):
    if submission_status not in {"pending_review", "verified", "rejected"}:
        raise HTTPException(status_code=422, detail="Invalid submission status")
    rows = db.execute(
        select(CodRemittance, Order)
        .join(Order, Order.id == CodRemittance.order_id)
        .where(CodRemittance.status == submission_status)
        .order_by(CodRemittance.created_at.asc()).limit(100)
    ).all()
    return [_data(item, order) | {"seller_user_id": item.seller_user_id} for item, order in rows]


@router.post("/admin/cod-remittances/{remittance_id}/review")
def review_cod_remittance(remittance_id: int, payload: CodRemittanceReview, admin: User = Depends(_admin), db: Session = Depends(get_db)):
    item = db.get(CodRemittance, remittance_id)
    if item is None:
        raise HTTPException(status_code=404, detail="COD remittance not found")
    order = db.get(Order, item.order_id)
    seller_order = db.get(SellerOrder, item.seller_order_id)
    if order is None or seller_order is None or order.payment_method != "cod":
        raise HTTPException(status_code=409, detail="Associated COD order is unavailable")
    next_status = "verified" if payload.action == "verify" else "rejected"
    claimed = db.execute(
        update(CodRemittance).where(
            CodRemittance.id == item.id, CodRemittance.status == "pending_review"
        ).values(
            status=next_status, reviewed_by_user_id=admin.id,
            review_note=payload.note.strip(), reviewed_at=datetime.now(timezone.utc),
        ).execution_options(synchronize_session=False)
    )
    if claimed.rowcount != 1:
        db.rollback()
        raise HTTPException(status_code=409, detail="Remittance has already been reviewed")
    if payload.action == "verify":
        sibling_orders = db.scalars(select(SellerOrder).where(
            SellerOrder.order_id == order.id,
            SellerOrder.status != "cancelled",
        )).all()
        all_remitted = True
        for sibling in sibling_orders:
            verified = db.scalar(select(CodRemittance.id).where(
                CodRemittance.seller_order_id == sibling.id,
                CodRemittance.status == "verified",
            ))
            if verified is None:
                all_remitted = False
                break
        if all_remitted:
            unpaid = db.execute(
                update(Order).where(
                    Order.id == order.id, Order.payment_method == "cod",
                    Order.payment_status == "unpaid",
                ).values(payment_status="paid").execution_options(synchronize_session=False)
            )
            if unpaid.rowcount != 1:
                db.rollback()
                raise HTTPException(status_code=409, detail="COD order payment state has changed")
            # Refresh because the conditional SQL update bypasses the ORM identity map.
            db.refresh(order, attribute_names=["payment_status"])
            record_verified_order_payment(db, order)
            mark_order_commissions_paid(db, order.id)
            # COD may be settled after the buyer has already confirmed delivery.
            # In that case release affiliate commissions and award buyer points now;
            # the normal delivery endpoint cannot do so because payment was unpaid then.
            if order.status == "completed":
                release_order_commissions(db, order.id)
                existing_points = db.scalar(select(BuyerPointLedgerEntry.id).where(
                    BuyerPointLedgerEntry.user_id == order.user_id,
                    BuyerPointLedgerEntry.source_type == "completed_order",
                    BuyerPointLedgerEntry.source_id == str(order.id),
                    BuyerPointLedgerEntry.entry_type == "earned",
                ))
                earned_points = order.total_amount_idr // 1000
                if existing_points is None and earned_points > 0:
                    db.add(BuyerPointLedgerEntry(
                        user_id=order.user_id,
                        points=earned_points,
                        entry_type="earned",
                        source_type="completed_order",
                        source_id=str(order.id),
                        description=f"Poin dari pesanan {order.order_number}",
                    ))
    db.commit()
    db.refresh(item)
    db.refresh(order)
    return _data(item, order) | {"payment_status": order.payment_status}
