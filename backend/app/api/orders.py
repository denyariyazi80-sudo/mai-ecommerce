from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.db import get_db
from app.dependencies import get_current_user
from app.models import CartItem, Order, OrderItem, Product, SellerOrder, Store, User
from app.schemas import (
    CartItemCreate,
    CartItemUpdate,
    CartLineResponse,
    CartResponse,
    CheckoutRequest,
    OrderItemResponse,
    OrderResponse,
)

router = APIRouter(tags=["cart and orders"])


def build_cart_response(db: Session, user_id: int) -> CartResponse:
    cart_items = db.scalars(
        select(CartItem).where(CartItem.user_id == user_id).order_by(CartItem.id.asc())
    ).all()
    lines = []
    for item in cart_items:
        product = db.get(Product, item.product_id)
        if product is None or product.status != "active":
            continue
        lines.append(CartLineResponse(
            product_id=product.id,
            product_name=product.name,
            unit_price_idr=product.price_idr,
            quantity=item.quantity,
            line_total_idr=product.price_idr * item.quantity,
        ))
    return CartResponse(
        items=lines,
        total_quantity=sum(line.quantity for line in lines),
        total_amount_idr=sum(line.line_total_idr for line in lines),
    )


@router.get("/cart", response_model=CartResponse)
def get_cart(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return build_cart_response(db, current_user.id)


@router.post("/cart/items", response_model=CartResponse, status_code=status.HTTP_201_CREATED)
def add_cart_item(
    payload: CartItemCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    product = db.get(Product, payload.product_id)
    if product is None or product.status != "active":
        raise HTTPException(status_code=404, detail="Active product not found")
    store = db.get(Store, product.store_id)
    if store is None or store.status != "active":
        raise HTTPException(status_code=404, detail="Product store is unavailable")
    if product.stock_quantity < payload.quantity:
        raise HTTPException(status_code=409, detail="Insufficient product stock")

    item = db.scalar(select(CartItem).where(
        CartItem.user_id == current_user.id,
        CartItem.product_id == product.id,
    ))
    if item:
        if item.quantity + payload.quantity > product.stock_quantity:
            raise HTTPException(status_code=409, detail="Requested quantity exceeds available stock")
        item.quantity += payload.quantity
    else:
        item = CartItem(user_id=current_user.id, product_id=product.id, quantity=payload.quantity)
        db.add(item)
    db.commit()
    return build_cart_response(db, current_user.id)


@router.patch("/cart/items/{product_id}", response_model=CartResponse)
def update_cart_item(
    product_id: int,
    payload: CartItemUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    item = db.scalar(select(CartItem).where(
        CartItem.user_id == current_user.id,
        CartItem.product_id == product_id,
    ))
    if item is None:
        raise HTTPException(status_code=404, detail="Cart item not found")
    product = db.get(Product, product_id)
    if product is None or product.status != "active":
        raise HTTPException(status_code=404, detail="Active product not found")
    if payload.quantity > product.stock_quantity:
        raise HTTPException(status_code=409, detail="Requested quantity exceeds available stock")
    item.quantity = payload.quantity
    db.commit()
    return build_cart_response(db, current_user.id)


@router.delete("/cart/items/{product_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_cart_item(
    product_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    item = db.scalar(select(CartItem).where(
        CartItem.user_id == current_user.id,
        CartItem.product_id == product_id,
    ))
    if item is None:
        raise HTTPException(status_code=404, detail="Cart item not found")
    db.delete(item)
    db.commit()
    return None


@router.post("/checkout", response_model=OrderResponse, status_code=status.HTTP_201_CREATED)
def checkout(
    payload: CheckoutRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    cart_items = db.scalars(
        select(CartItem).where(CartItem.user_id == current_user.id).order_by(CartItem.id.asc())
    ).all()
    if not cart_items:
        raise HTTPException(status_code=409, detail="Cart is empty")

    prepared = []
    total = 0
    for cart_item in cart_items:
        product = db.get(Product, cart_item.product_id)
        if product is None or product.status != "active":
            raise HTTPException(status_code=409, detail="A cart product is no longer available")
        store = db.get(Store, product.store_id)
        if store is None or store.status != "active":
            raise HTTPException(status_code=409, detail="A product store is unavailable")
        if product.stock_quantity < cart_item.quantity:
            raise HTTPException(status_code=409, detail=f"Insufficient stock for {product.name}")
        line_total = product.price_idr * cart_item.quantity
        total += line_total
        prepared.append((cart_item, product))

    order = Order(
        user_id=current_user.id,
        order_number=f"MAI-{uuid4().hex[:12].upper()}",
        status="pending",
        payment_status="unpaid",
        total_amount_idr=total,
        shipping_address=payload.shipping_address.strip(),
    )
    db.add(order)
    db.flush()

    seller_orders = {}
    for cart_item, product in prepared:
        reserved = db.execute(
            update(Product).where(
                Product.id == product.id,
                Product.status == "active",
                Product.stock_quantity >= cart_item.quantity,
            ).values(stock_quantity=Product.stock_quantity - cart_item.quantity)
            .execution_options(synchronize_session=False)
        )
        if reserved.rowcount != 1:
            db.rollback()
            raise HTTPException(status_code=409, detail="Stock changed during checkout; please review your cart")
        seller_order = seller_orders.get(product.store_id)
        if seller_order is None:
            seller_order = SellerOrder(
                order_id=order.id,
                store_id=product.store_id,
                status="pending",
                total_amount_idr=0,
            )
            db.add(seller_order)
            db.flush()
            seller_orders[product.store_id] = seller_order
        line_total = product.price_idr * cart_item.quantity
        seller_order.total_amount_idr += line_total
        line = OrderItem(
            order_id=order.id,
            seller_order_id=seller_order.id,
            product_id=product.id,
            store_id=product.store_id,
            product_name=product.name,
            unit_price_idr=product.price_idr,
            quantity=cart_item.quantity,
        )
        db.add(line)
        db.delete(cart_item)

    db.commit()
    db.refresh(order)
    order_lines = db.scalars(select(OrderItem).where(OrderItem.order_id == order.id)).all()
    return OrderResponse(
        order_number=order.order_number,
        status=order.status,
        payment_status=order.payment_status,
        total_amount_idr=order.total_amount_idr,
        shipping_address=order.shipping_address,
        items=[
            OrderItemResponse(
                product_id=line.product_id,
                store_id=line.store_id,
                product_name=line.product_name,
                unit_price_idr=line.unit_price_idr,
                quantity=line.quantity,
            )
            for line in order_lines
        ],
    )


@router.get("/orders", response_model=list[OrderResponse])
def list_my_orders(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    orders = db.scalars(
        select(Order).where(Order.user_id == current_user.id).order_by(Order.created_at.desc())
    ).all()
    results = []
    for order in orders:
        lines = db.scalars(select(OrderItem).where(OrderItem.order_id == order.id)).all()
        results.append(OrderResponse(
            order_number=order.order_number,
            status=order.status,
            payment_status=order.payment_status,
            total_amount_idr=order.total_amount_idr,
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
        ))
    return results
