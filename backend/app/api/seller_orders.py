from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.db import get_db
from app.dependencies import get_current_user
from app.models import Order, OrderItem, OrderStatusHistory, Product, SellerOrder, Store, User
from app.schemas import OrderItemResponse, SellerOrderResponse, SellerOrderStatusUpdate, SellerShipmentUpdate

router = APIRouter(prefix="/seller", tags=["seller order management"])


def seller_store(db: Session, user: User) -> Store:
    if user.role != "seller":
        raise HTTPException(status_code=403, detail="Approved seller access is required")
    store = db.scalar(select(Store).where(Store.owner_user_id == user.id))
    if store is None or store.status != "active":
        raise HTTPException(status_code=403, detail="An active seller store is required")
    return store


def serialize_seller_order(db: Session, seller_order: SellerOrder) -> SellerOrderResponse:
    order = db.get(Order, seller_order.order_id)
    lines = db.scalars(
        select(OrderItem).where(OrderItem.seller_order_id == seller_order.id)
    ).all()
    return SellerOrderResponse(
        seller_order_id=seller_order.id,
        order_number=order.order_number,
        store_id=seller_order.store_id,
        status=seller_order.status,
        total_amount_idr=seller_order.total_amount_idr,
        shipping_address=order.shipping_address,
        payment_method=order.payment_method,
        payment_status=order.payment_status,
        courier_name=seller_order.courier_name,
        tracking_number=seller_order.tracking_number,
        shipped_at=seller_order.shipped_at.isoformat() if seller_order.shipped_at else None,
        items=[
            OrderItemResponse(
                product_id=line.product_id,
                store_id=line.store_id,
                product_name=line.product_name,
                unit_price_idr=line.unit_price_idr,
                quantity=line.quantity,
            )
            for line in lines
        ],
    )


@router.get("/orders", response_model=list[SellerOrderResponse])
def list_seller_orders(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    store = seller_store(db, current_user)
    orders = db.scalars(
        select(SellerOrder)
        .where(SellerOrder.store_id == store.id)
        .order_by(SellerOrder.created_at.desc())
    ).all()
    return [serialize_seller_order(db, item) for item in orders]


@router.patch("/orders/{seller_order_id}/shipment", response_model=SellerOrderResponse)
def update_seller_shipment(
    seller_order_id: int,
    payload: SellerShipmentUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    store = seller_store(db, current_user)
    seller_order = db.get(SellerOrder, seller_order_id)
    if seller_order is None or seller_order.store_id != store.id:
        raise HTTPException(status_code=404, detail="Seller order not found")
    if seller_order.status not in {"pending", "processing"}:
        raise HTTPException(status_code=409, detail="Shipment details can only be changed before shipping")
    seller_order.courier_name = payload.courier_name.strip()
    seller_order.tracking_number = payload.tracking_number.strip()
    db.commit()
    db.refresh(seller_order)
    return serialize_seller_order(db, seller_order)


@router.patch("/orders/{seller_order_id}/status", response_model=SellerOrderResponse)
def update_seller_order_status(
    seller_order_id: int,
    payload: SellerOrderStatusUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    store = seller_store(db, current_user)
    seller_order = db.get(SellerOrder, seller_order_id)
    if seller_order is None or seller_order.store_id != store.id:
        raise HTTPException(status_code=404, detail="Seller order not found")

    if payload.status == "cancelled":
        raise HTTPException(
            status_code=409,
            detail="Seller cannot cancel an individual seller order; the buyer must cancel the entire unpaid order or use the support/refund workflow",
        )

    transitions = {
        "pending": {"processing", "cancelled"},
        "processing": {"shipped", "cancelled"},
        "shipped": set(),  # Delivery completion is confirmed by the buyer, not the seller.
        "completed": set(),
        "cancelled": set(),
    }
    if payload.status not in transitions[seller_order.status]:
        raise HTTPException(
            status_code=409,
            detail=f"Cannot change seller order from {seller_order.status} to {payload.status}",
        )

    parent_order = db.get(Order, seller_order.order_id)
    if payload.status == "processing" and parent_order is not None:
        if parent_order.payment_method != "cod" and parent_order.payment_status != "paid":
            raise HTTPException(status_code=409, detail="Payment must be verified before the seller can process this order")
    if payload.status == "cancelled" and parent_order is not None:
        if parent_order.payment_status == "paid":
            raise HTTPException(
                status_code=409,
                detail="Paid orders cannot be cancelled by the seller; use the refund workflow",
            )

    previous_seller_status = seller_order.status
    if payload.status == "cancelled":
        # Conditional status transition ensures stock is restored only once.
        claimed = db.execute(
            update(SellerOrder)
            .where(SellerOrder.id == seller_order.id, SellerOrder.store_id == store.id, SellerOrder.status == previous_seller_status)
            .values(status="cancelled")
            .execution_options(synchronize_session=False)
        )
        if claimed.rowcount != 1:
            db.rollback()
            raise HTTPException(status_code=409, detail="Seller order status changed; refresh and try again")
        lines = db.scalars(select(OrderItem).where(OrderItem.seller_order_id == seller_order.id)).all()
        for line in lines:
            restored = db.execute(
                update(Product).where(Product.id == line.product_id)
                .values(stock_quantity=Product.stock_quantity + line.quantity)
                .execution_options(synchronize_session=False)
            )
            if restored.rowcount != 1:
                db.rollback()
                raise HTTPException(status_code=409, detail="Unable to restore product stock")
        seller_order.status = "cancelled"
    else:
        if payload.status == "shipped":
            if not seller_order.courier_name or not seller_order.tracking_number:
                raise HTTPException(status_code=409, detail="Add courier and tracking number before marking the order as shipped")
            seller_order.shipped_at = datetime.now(timezone.utc)
        claimed = db.execute(
            update(SellerOrder)
            .where(SellerOrder.id == seller_order.id, SellerOrder.store_id == store.id, SellerOrder.status == previous_seller_status)
            .values(status=payload.status)
            .execution_options(synchronize_session=False)
        )
        if claimed.rowcount != 1:
            db.rollback()
            raise HTTPException(status_code=409, detail="Seller order status changed; refresh and try again")
        seller_order.status = payload.status

    db.flush()
    parent = db.get(Order, seller_order.order_id)
    sibling_orders = db.scalars(select(SellerOrder).where(SellerOrder.order_id == seller_order.order_id)).all()
    statuses = [item.status for item in sibling_orders]
    active_statuses = [value for value in statuses if value != "cancelled"]
    if parent is not None:
        previous_parent_status = parent.status
        if not active_statuses:
            parent.status = "cancelled"
        elif all(value in {"completed", "cancelled"} for value in statuses):
            parent.status = "completed"
        elif all(value in {"shipped", "completed", "cancelled"} for value in statuses):
            parent.status = "shipped"
        elif "processing" in statuses:
            parent.status = "processing"
        else:
            parent.status = "pending"
        if parent.status != previous_parent_status:
            db.add(OrderStatusHistory(order_id=parent.id, from_status=previous_parent_status, to_status=parent.status, changed_by_user_id=current_user.id, note=f"Status diperbarui seller toko {store.name}"))
    db.commit()
    db.refresh(seller_order)
    return serialize_seller_order(db, seller_order)
