from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.dependencies import get_current_user
from app.models import Order, OrderItem, Product, SellerOrder, Store, User
from app.schemas import OrderItemResponse, SellerOrderResponse, SellerOrderStatusUpdate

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

    transitions = {
        "pending": {"processing", "cancelled"},
        "processing": {"shipped", "cancelled"},
        "shipped": {"completed"},
        "completed": set(),
        "cancelled": set(),
    }
    if payload.status not in transitions[seller_order.status]:
        raise HTTPException(
            status_code=409,
            detail=f"Cannot change seller order from {seller_order.status} to {payload.status}",
        )

    if payload.status == "cancelled":
        lines = db.scalars(
            select(OrderItem).where(OrderItem.seller_order_id == seller_order.id)
        ).all()
        for line in lines:
            product = db.get(Product, line.product_id)
            if product is not None:
                product.stock_quantity += line.quantity
        seller_order.status = "cancelled"
        parent = db.get(Order, seller_order.order_id)
        other_orders = db.scalars(
            select(SellerOrder).where(
                SellerOrder.order_id == seller_order.order_id,
                SellerOrder.id != seller_order.id,
            )
        ).all()
        if parent is not None and all(item.status == "cancelled" for item in other_orders):
            parent.status = "cancelled"
    else:
        seller_order.status = payload.status

    db.commit()
    db.refresh(seller_order)
    return serialize_seller_order(db, seller_order)
