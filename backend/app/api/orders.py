from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.db import get_db
from app.dependencies import get_current_user
from app.models import CartItem, Order, OrderItem, OrderStatusHistory, Product, SellerOrder, Store, User
from app.address_models import BuyerAddress
from app.accounting import release_completed_order_proceeds
from app.reward_models import BuyerPointLedgerEntry
from app.logistics_models import Shipment
from app.reward_campaign_models import BuyerVoucher, BuyerVoucherRedemption
from app.affiliate_models import AffiliateProfile, AffiliateProductLink, AffiliateCommission
from app.affiliate_commissions import void_unpaid_order_commissions, release_order_commissions
from datetime import datetime, timezone
from app.api.rewards import _expired
from app.schemas import CartItemCreate, CartItemUpdate, CartLineResponse, CartResponse, CheckoutRequest, OrderItemResponse, OrderResponse, OrderShipmentResponse

router = APIRouter(tags=["cart and orders"])


def build_order_shipments(db: Session, order_id: int) -> list[OrderShipmentResponse]:
    seller_orders = db.scalars(select(SellerOrder).where(SellerOrder.order_id == order_id).order_by(SellerOrder.id.asc())).all()
    return [
        OrderShipmentResponse(
            store_id=item.store_id,
            status=item.status,
            courier_name=item.courier_name,
            tracking_number=item.tracking_number,
            shipped_at=item.shipped_at.isoformat() if item.shipped_at else None,
        )
        for item in seller_orders
    ]


def build_cart_response(db: Session, user_id: int) -> CartResponse:
    cart_items = db.scalars(select(CartItem).where(CartItem.user_id == user_id).order_by(CartItem.id.asc())).all()
    lines = []
    for item in cart_items:
        product = db.get(Product, item.product_id)
        if product is None or product.status != "active":
            continue
        lines.append(CartLineResponse(
            product_id=product.id, product_name=product.name, unit_price_idr=product.price_idr,
            quantity=item.quantity, line_total_idr=product.price_idr * item.quantity,
        ))
    return CartResponse(
        items=lines, total_quantity=sum(line.quantity for line in lines),
        total_amount_idr=sum(line.line_total_idr for line in lines),
    )


@router.get("/cart", response_model=CartResponse)
def get_cart(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return build_cart_response(db, current_user.id)


@router.post("/cart/items", response_model=CartResponse, status_code=status.HTTP_201_CREATED)
def add_cart_item(payload: CartItemCreate, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    product = db.get(Product, payload.product_id)
    if product is None or product.status != "active":
        raise HTTPException(status_code=404, detail="Active product not found")
    store = db.get(Store, product.store_id)
    if store is None or store.status != "active":
        raise HTTPException(status_code=404, detail="Product store is unavailable")
    if product.stock_quantity < payload.quantity:
        raise HTTPException(status_code=409, detail="Insufficient product stock")
    item = db.scalar(select(CartItem).where(CartItem.user_id == current_user.id, CartItem.product_id == product.id))
    if item:
        if item.quantity + payload.quantity > product.stock_quantity:
            raise HTTPException(status_code=409, detail="Requested quantity exceeds available stock")
        item.quantity += payload.quantity
    else:
        db.add(CartItem(user_id=current_user.id, product_id=product.id, quantity=payload.quantity))
    db.commit()
    return build_cart_response(db, current_user.id)


@router.patch("/cart/items/{product_id}", response_model=CartResponse)
def update_cart_item(product_id: int, payload: CartItemUpdate, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    item = db.scalar(select(CartItem).where(CartItem.user_id == current_user.id, CartItem.product_id == product_id))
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
def remove_cart_item(product_id: int, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    item = db.scalar(select(CartItem).where(CartItem.user_id == current_user.id, CartItem.product_id == product_id))
    if item is None:
        raise HTTPException(status_code=404, detail="Cart item not found")
    db.delete(item)
    db.commit()
    return None


@router.post("/checkout", response_model=OrderResponse, status_code=status.HTTP_201_CREATED)
def checkout(payload: CheckoutRequest, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    # Lock this buyer's cart rows for the duration of checkout. On PostgreSQL,
    # concurrent checkout requests wait for the first transaction; after it commits
    # and removes the cart rows, the waiting request sees an empty cart.
    cart_items = db.scalars(
        select(CartItem)
        .where(CartItem.user_id == current_user.id)
        .order_by(CartItem.id.asc())
        .with_for_update()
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
        total += product.price_idr * cart_item.quantity
        prepared.append((cart_item, product))

    if payload.address_id is not None:
        address = db.scalar(select(BuyerAddress).where(
            BuyerAddress.id == payload.address_id,
            BuyerAddress.user_id == current_user.id,
        ))
        if address is None:
            raise HTTPException(status_code=404, detail="Saved delivery address not found")
        shipping_address = ", ".join(part for part in [
            address.recipient_name, address.phone, address.address_line,
            address.district, address.city, address.province, address.postal_code,
            f"Catatan: {address.notes}" if address.notes else "",
        ] if part)
    else:
        shipping_address = payload.shipping_address.strip()

    redemption = None
    voucher = None
    discount = 0
    if payload.voucher_redemption_code:
        redemption = db.scalar(select(BuyerVoucherRedemption).where(
            BuyerVoucherRedemption.redemption_code == payload.voucher_redemption_code,
            BuyerVoucherRedemption.user_id == current_user.id,
            BuyerVoucherRedemption.status == "issued",
        ))
        if redemption is None:
            raise HTTPException(status_code=404, detail="Kode voucher tidak ditemukan atau sudah digunakan")
        voucher = db.get(BuyerVoucher, redemption.voucher_id)
        if voucher is None or not voucher.is_active or _expired(voucher.expires_at, datetime.now(timezone.utc)):
            raise HTTPException(status_code=409, detail="Voucher sudah tidak berlaku")
        if total < voucher.min_spend_idr:
            raise HTTPException(status_code=409, detail=f"Minimum belanja voucher adalah Rp{voucher.min_spend_idr:,}")
        discount = total * voucher.discount_value // 100 if voucher.discount_type == "percent" else voucher.discount_value
        discount = min(discount, total - 1)
    payable = total - discount

    affiliate_link = None
    affiliate_profile = None
    affiliate_product = None
    eligible_sales = 0
    if payload.affiliate_code:
        affiliate_link = db.scalar(select(AffiliateProductLink).where(AffiliateProductLink.code == payload.affiliate_code.upper()))
        if affiliate_link is None:
            raise HTTPException(status_code=404, detail="Kode affiliate tidak ditemukan")
        affiliate_profile = db.scalar(select(AffiliateProfile).where(
            AffiliateProfile.user_id == affiliate_link.affiliate_user_id,
            AffiliateProfile.status == "approved",
        ))
        affiliate_product = next((product for _, product in prepared if product.id == affiliate_link.product_id), None)
        if affiliate_profile is None or affiliate_product is None:
            raise HTTPException(status_code=409, detail="Kode affiliate tidak sesuai dengan produk dalam keranjang")
        affiliate_store = db.get(Store, affiliate_product.store_id)
        if affiliate_profile.user_id == current_user.id or (affiliate_store and affiliate_store.owner_user_id == affiliate_profile.user_id):
            raise HTTPException(status_code=409, detail="Komisi tidak berlaku untuk pembelian sendiri")
        gross_eligible = affiliate_product.price_idr * next(item.quantity for item, product in prepared if product.id == affiliate_product.id)
        allocated_discount = (discount * gross_eligible // total) if total else 0
        eligible_sales = max(0, gross_eligible - allocated_discount)

    order = Order(
        user_id=current_user.id, order_number=f"MAI-{uuid4().hex[:12].upper()}",
        status="pending", payment_status="unpaid", payment_method=payload.payment_method,
        total_amount_idr=payable, subtotal_amount_idr=total, discount_amount_idr=discount,
        voucher_redemption_id=redemption.id if redemption else None, shipping_address=shipping_address,
    )
    db.add(order)
    db.flush()
    db.add(OrderStatusHistory(order_id=order.id, from_status=None, to_status="pending", changed_by_user_id=current_user.id, note="Pesanan dibuat"))

    seller_orders = {}
    for cart_item, product in prepared:
        reserved = db.execute(update(Product).where(
            Product.id == product.id, Product.status == "active",
            Product.stock_quantity >= cart_item.quantity,
        ).values(stock_quantity=Product.stock_quantity - cart_item.quantity).execution_options(synchronize_session=False))
        if reserved.rowcount != 1:
            db.rollback()
            raise HTTPException(status_code=409, detail="Stock changed during checkout; please review your cart")
        seller_order = seller_orders.get(product.store_id)
        if seller_order is None:
            seller_order = SellerOrder(order_id=order.id, store_id=product.store_id, status="pending", total_amount_idr=0)
            db.add(seller_order)
            db.flush()
            seller_orders[product.store_id] = seller_order
        seller_order.total_amount_idr += product.price_idr * cart_item.quantity
        db.add(OrderItem(
            order_id=order.id, seller_order_id=seller_order.id, product_id=product.id,
            store_id=product.store_id, product_name=product.name,
            unit_price_idr=product.price_idr, quantity=cart_item.quantity,
        ))
        db.delete(cart_item)

    if discount and seller_orders:
        remaining = discount
        seller_rows = list(seller_orders.values())
        for index, seller_order in enumerate(seller_rows):
            share = remaining if index == len(seller_rows) - 1 else discount * seller_order.total_amount_idr // total
            seller_order.total_amount_idr -= share
            remaining -= share
    if redemption is not None:
        claimed_voucher = db.execute(update(BuyerVoucherRedemption).where(
            BuyerVoucherRedemption.id == redemption.id,
            BuyerVoucherRedemption.user_id == current_user.id,
            BuyerVoucherRedemption.status == "issued",
        ).values(status="used").execution_options(synchronize_session=False))
        if claimed_voucher.rowcount != 1:
            db.rollback()
            raise HTTPException(status_code=409, detail="Voucher sudah digunakan pada checkout lain")

    if affiliate_link and affiliate_profile and eligible_sales > 0:
        rate = affiliate_profile.commission_rate_bps
        db.add(AffiliateCommission(
            order_id=order.id,
            affiliate_user_id=affiliate_profile.user_id,
            affiliate_link_id=affiliate_link.id,
            product_id=affiliate_link.product_id,
            eligible_sales_idr=eligible_sales,
            commission_rate_bps=rate,
            commission_amount_idr=eligible_sales * rate // 10000,
            status="pending_payment",
        ))

    db.commit()
    db.refresh(order)
    order_lines = db.scalars(select(OrderItem).where(OrderItem.order_id == order.id)).all()
    return OrderResponse(
        order_number=order.order_number, status=order.status, payment_status=order.payment_status,
        payment_method=order.payment_method, total_amount_idr=order.total_amount_idr, subtotal_amount_idr=order.subtotal_amount_idr, discount_amount_idr=order.discount_amount_idr,
        shipping_address=order.shipping_address,
        items=[OrderItemResponse(
            product_id=line.product_id, store_id=line.store_id, product_name=line.product_name,
            unit_price_idr=line.unit_price_idr, quantity=line.quantity,
        ) for line in order_lines],
        shipments=build_order_shipments(db, order.id),
    )


@router.get("/orders", response_model=list[OrderResponse])
def list_my_orders(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    orders = db.scalars(select(Order).where(Order.user_id == current_user.id).order_by(Order.created_at.desc())).all()
    results = []
    for order in orders:
        lines = db.scalars(select(OrderItem).where(OrderItem.order_id == order.id)).all()
        results.append(OrderResponse(
            order_number=order.order_number, status=order.status, payment_status=order.payment_status,
            payment_method=order.payment_method, total_amount_idr=order.total_amount_idr, subtotal_amount_idr=order.subtotal_amount_idr, discount_amount_idr=order.discount_amount_idr,
            shipping_address=order.shipping_address,
            items=[OrderItemResponse(
                product_id=line.product_id, store_id=line.store_id, product_name=line.product_name,
                unit_price_idr=line.unit_price_idr, quantity=line.quantity,
            ) for line in lines],
            shipments=build_order_shipments(db, order.id),
        ))
    return results


@router.get("/orders/{order_number}/history")
def get_order_status_history(order_number: str, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    order = db.scalar(select(Order).where(Order.order_number == order_number, Order.user_id == current_user.id))
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    history = db.scalars(select(OrderStatusHistory).where(OrderStatusHistory.order_id == order.id).order_by(OrderStatusHistory.created_at.asc(), OrderStatusHistory.id.asc())).all()
    return [{"from_status": item.from_status, "to_status": item.to_status, "note": item.note, "created_at": item.created_at.isoformat()} for item in history]


@router.post("/orders/{order_number}/cancel", response_model=OrderResponse)
def cancel_my_order(order_number: str, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    order = db.scalar(select(Order).where(Order.order_number == order_number, Order.user_id == current_user.id))
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    # Compare-and-set prevents two simultaneous cancellation requests from restoring stock twice.
    claimed = db.execute(
        update(Order)
        .where(Order.id == order.id, Order.status == "pending", Order.payment_status == "unpaid")
        .values(status="cancelled")
        .execution_options(synchronize_session=False)
    )
    if claimed.rowcount != 1:
        db.rollback()
        raise HTTPException(status_code=409, detail="Only unpaid pending orders can be cancelled")
    seller_orders = db.scalars(select(SellerOrder).where(SellerOrder.order_id == order.id)).all()
    if not seller_orders or any(item.status != "pending" for item in seller_orders):
        db.rollback()
        raise HTTPException(status_code=409, detail="Order processing has already started")
    claimed_sellers = db.execute(
        update(SellerOrder)
        .where(SellerOrder.order_id == order.id, SellerOrder.status == "pending")
        .values(status="cancelled")
        .execution_options(synchronize_session=False)
    )
    if claimed_sellers.rowcount != len(seller_orders):
        db.rollback()
        raise HTTPException(status_code=409, detail="Order processing has already started")
    lines = db.scalars(select(OrderItem).where(OrderItem.order_id == order.id)).all()
    for line in lines:
        restored = db.execute(update(Product).where(Product.id == line.product_id).values(stock_quantity=Product.stock_quantity + line.quantity).execution_options(synchronize_session=False))
        if restored.rowcount != 1:
            db.rollback()
            raise HTTPException(status_code=409, detail="Unable to restore product stock")
    order.status = "cancelled"
    for seller_order in seller_orders:
        seller_order.status = "cancelled"
    if order.voucher_redemption_id is not None:
        db.execute(update(BuyerVoucherRedemption).where(
            BuyerVoucherRedemption.id == order.voucher_redemption_id,
            BuyerVoucherRedemption.status == "used",
        ).values(status="issued").execution_options(synchronize_session=False))
    void_unpaid_order_commissions(db, order.id)
    db.add(OrderStatusHistory(order_id=order.id, from_status="pending", to_status="cancelled", changed_by_user_id=current_user.id, note="Dibatalkan oleh pembeli; stok dan voucher dikembalikan"))
    db.commit()
    db.refresh(order)
    order_lines = db.scalars(select(OrderItem).where(OrderItem.order_id == order.id)).all()
    return OrderResponse(order_number=order.order_number, status=order.status, payment_status=order.payment_status, payment_method=order.payment_method, total_amount_idr=order.total_amount_idr, subtotal_amount_idr=order.subtotal_amount_idr, discount_amount_idr=order.discount_amount_idr, shipping_address=order.shipping_address, items=[OrderItemResponse(product_id=line.product_id, store_id=line.store_id, product_name=line.product_name, unit_price_idr=line.unit_price_idr, quantity=line.quantity) for line in order_lines], shipments=build_order_shipments(db, order.id))


@router.post("/orders/{order_number}/confirm-delivery", response_model=OrderResponse)
def confirm_order_delivery(
    order_number: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    order = db.scalar(select(Order).where(
        Order.order_number == order_number,
        Order.user_id == current_user.id,
    ))
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    seller_orders = db.scalars(
        select(SellerOrder).where(SellerOrder.order_id == order.id)
    ).all()
    if not seller_orders or any(item.status not in {"shipped", "completed"} for item in seller_orders):
        raise HTTPException(status_code=409, detail="All active seller shipments must be marked shipped before delivery confirmation")
    if order.status not in {"shipped", "completed"}:
        raise HTTPException(status_code=409, detail="Order is not ready for delivery confirmation")

    claimed = db.execute(
        update(Order)
        .where(Order.id == order.id, Order.user_id == current_user.id, Order.status == "shipped")
        .values(status="completed")
        .execution_options(synchronize_session=False)
    )
    if claimed.rowcount != 1:
        db.rollback()
        raise HTTPException(status_code=409, detail="Order has already been confirmed or changed")
    for seller_order in seller_orders:
        if seller_order.status == "shipped":
            seller_order.status = "completed"
        shipment = db.scalar(select(Shipment).where(Shipment.seller_order_id == seller_order.id))
        if shipment is not None:
            shipment.status = "delivered"
            shipment.delivered_at = datetime.now(timezone.utc)
    release_completed_order_proceeds(db, order.id)
    if order.payment_status == "paid":
        release_order_commissions(db, order.id)
    # Reward points are issued only after delivery confirmation and verified payment.
    # The unique source constraint prevents duplicate awards for the same order.
    if order.payment_status == "paid":
        earned_points = order.total_amount_idr // 1000
        if earned_points > 0:
            db.add(BuyerPointLedgerEntry(
                user_id=order.user_id,
                points=earned_points,
                entry_type="earned",
                source_type="completed_order",
                source_id=str(order.id),
                description=f"Poin dari pesanan {order.order_number}",
            ))
    db.add(OrderStatusHistory(
        order_id=order.id,
        from_status="shipped",
        to_status="completed",
        changed_by_user_id=current_user.id,
        note="Pembeli mengonfirmasi pesanan telah diterima",
    ))
    db.commit()
    db.refresh(order)
    lines = db.scalars(select(OrderItem).where(OrderItem.order_id == order.id)).all()
    return OrderResponse(
        order_number=order.order_number,
        status=order.status,
        payment_status=order.payment_status,
        payment_method=order.payment_method,
        total_amount_idr=order.total_amount_idr, subtotal_amount_idr=order.subtotal_amount_idr, discount_amount_idr=order.discount_amount_idr,
        shipping_address=order.shipping_address,
        items=[OrderItemResponse(
            product_id=line.product_id, store_id=line.store_id,
            product_name=line.product_name, unit_price_idr=line.unit_price_idr,
            quantity=line.quantity,
        ) for line in lines],
        shipments=build_order_shipments(db, order.id),
    )
