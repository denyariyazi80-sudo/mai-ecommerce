"""D1-native checkout and buyer order endpoints.

Checkout is committed as one D1 batch. The initial D1 implementation supports
manual shipping addresses and payment method selection; saved-address,
voucher, affiliate commission, payment-gateway, and COD remittance integrations
remain separate migrations.
"""
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, status

from app.d1 import D1Database, get_d1
from app.d1_dependencies import get_current_user_d1
from app.schemas import CheckoutRequest, OrderItemResponse, OrderResponse, OrderShipmentResponse
from app.d1_accounting import release_completed_order_proceeds

router = APIRouter(tags=["D1 checkout and buyer orders"])


async def _order_response(db: D1Database, order: dict) -> OrderResponse:
    items = await db.all(
        """SELECT product_id, store_id, product_name, unit_price_idr, quantity
           FROM order_items WHERE order_id = ? ORDER BY id""",
        (order["id"],),
    )
    shipments = await db.all(
        """SELECT store_id, status, courier_name, tracking_number, shipped_at
           FROM seller_orders WHERE order_id = ? ORDER BY id""",
        (order["id"],),
    )
    return OrderResponse(
        order_number=order["order_number"],
        status=order["status"],
        payment_status=order["payment_status"],
        payment_method=order["payment_method"],
        total_amount_idr=order["total_amount_idr"],
        subtotal_amount_idr=order["subtotal_amount_idr"],
        discount_amount_idr=order["discount_amount_idr"],
        shipping_address=order["shipping_address"],
        items=[OrderItemResponse(**row) for row in items],
        shipments=[OrderShipmentResponse(**row) for row in shipments],
    )


@router.post("/checkout", response_model=OrderResponse, status_code=status.HTTP_201_CREATED)
async def checkout(
    payload: CheckoutRequest,
    user: dict = Depends(get_current_user_d1),
    db: D1Database = Depends(get_d1),
):
    if payload.address_id is not None:
        address = await db.first(
            "SELECT * FROM buyer_addresses WHERE id=? AND user_id=?",
            (payload.address_id, user["id"]),
        )
        if address is None:
            raise HTTPException(status_code=404, detail="Saved delivery address not found")
        shipping_address = ", ".join(part for part in [
            address["recipient_name"], address["phone"], address["address_line"],
            address["district"], address["city"], address["province"], address["postal_code"],
            f"Catatan: {address['notes']}" if address["notes"] else "",
        ] if part)
    else:
        shipping_address = (payload.shipping_address or "").strip()
    if len(shipping_address) < 10:
        raise HTTPException(status_code=422, detail="Alamat pengiriman wajib diisi lengkap")

    cart = await db.all(
        """SELECT c.product_id, c.quantity, p.store_id, p.name, p.price_idr,
                  p.stock_quantity, p.status AS product_status, s.status AS store_status
           FROM cart_items c
           JOIN products p ON p.id = c.product_id
           JOIN stores s ON s.id = p.store_id
           WHERE c.user_id = ? ORDER BY c.id""",
        (user["id"],),
    )
    if not cart:
        raise HTTPException(status_code=409, detail="Cart is empty")
    for item in cart:
        if item["product_status"] != "active" or item["store_status"] != "active":
            raise HTTPException(status_code=409, detail="A cart product or store is unavailable")
        if item["stock_quantity"] < item["quantity"]:
            raise HTTPException(status_code=409, detail=f"Insufficient stock for {item['name']}")

    subtotal = sum(item["price_idr"] * item["quantity"] for item in cart)
    affiliate = None
    affiliate_commission_amount = 0
    if payload.affiliate_code:
        affiliate = await db.first(
            """SELECT l.id AS link_id, l.affiliate_user_id, l.product_id,
                      a.commission_rate_bps, p.store_id, s.owner_user_id
               FROM affiliate_product_links l
               JOIN affiliate_profiles a ON a.user_id=l.affiliate_user_id
               JOIN products p ON p.id=l.product_id
               JOIN stores s ON s.id=p.store_id
               WHERE l.code=? AND a.status='approved'""",
            (payload.affiliate_code.upper(),),
        )
        if affiliate is None:
            raise HTTPException(status_code=404, detail="Affiliate code not found or inactive")
        matching_line = next((item for item in cart if item["product_id"] == affiliate["product_id"]), None)
        if matching_line is None:
            raise HTTPException(status_code=409, detail="Affiliate code does not match a product in your cart")
        if affiliate["affiliate_user_id"] == user["id"] or affiliate["owner_user_id"] == affiliate["affiliate_user_id"]:
            raise HTTPException(status_code=409, detail="Self-purchase is not eligible for affiliate commission")
        eligible_sales = matching_line["price_idr"] * matching_line["quantity"]
        affiliate_commission_amount = eligible_sales * affiliate["commission_rate_bps"] // 10000
    order_number = f"RAMEIN-{uuid4().hex[:12].upper()}"
    statements = [
        (
            """INSERT INTO orders
               (user_id, order_number, status, payment_status, payment_method,
                total_amount_idr, subtotal_amount_idr, discount_amount_idr, shipping_address)
               SELECT ?, ?, 'pending', 'unpaid', ?, ?, ?, 0, ?
               WHERE (SELECT COUNT(*) FROM cart_items WHERE user_id = ?) > 0
                 AND (SELECT COUNT(*) FROM cart_items c
                      JOIN products p ON p.id=c.product_id
                      JOIN stores s ON s.id=p.store_id
                      WHERE c.user_id=? AND p.status='active' AND s.status='active'
                        AND p.stock_quantity >= c.quantity)
                     = (SELECT COUNT(*) FROM cart_items WHERE user_id=?)""",
            (user["id"], order_number, payload.payment_method, subtotal, subtotal,
             shipping_address, user["id"], user["id"], user["id"]),
        ),
        (
            """INSERT INTO order_status_history (order_id, from_status, to_status, changed_by_user_id, note)
               SELECT id, NULL, 'pending', ?, 'Pesanan dibuat'
               FROM orders WHERE order_number=?""",
            (user["id"], order_number),
        ),
        (
            """INSERT INTO seller_orders (order_id, store_id, status, total_amount_idr)
               SELECT o.id, p.store_id, 'pending', SUM(p.price_idr * c.quantity)
               FROM orders o JOIN cart_items c ON c.user_id=o.user_id
               JOIN products p ON p.id=c.product_id
               WHERE o.order_number=? GROUP BY p.store_id""",
            (order_number,),
        ),
        (
            """UPDATE products SET stock_quantity = stock_quantity - (
                 SELECT c.quantity FROM cart_items c
                 WHERE c.user_id=? AND c.product_id=products.id
               )
               WHERE id IN (SELECT product_id FROM cart_items WHERE user_id=?)
                 AND EXISTS (SELECT 1 FROM orders WHERE order_number=?)""",
            (user["id"], user["id"], order_number),
        ),
        (
            """INSERT INTO order_items
               (order_id, seller_order_id, product_id, store_id, product_name, unit_price_idr, quantity)
               SELECT o.id, so.id, p.id, p.store_id, p.name, p.price_idr, c.quantity
               FROM orders o JOIN cart_items c ON c.user_id=o.user_id
               JOIN products p ON p.id=c.product_id
               JOIN seller_orders so ON so.order_id=o.id AND so.store_id=p.store_id
               WHERE o.order_number=?""",
            (order_number,),
        ),
        (
            """INSERT INTO affiliate_commissions
               (order_id, affiliate_user_id, affiliate_link_id, product_id,
                eligible_sales_idr, commission_rate_bps, commission_amount_idr, status)
               SELECT o.id, ?, ?, ?, ?, ?, ?, 'pending_payment'
               FROM orders o WHERE o.order_number=?""",
            (
                affiliate["affiliate_user_id"], affiliate["link_id"], affiliate["product_id"],
                eligible_sales, affiliate["commission_rate_bps"], affiliate_commission_amount,
                order_number,
            ),
        ) if affiliate else (
            "SELECT 1 WHERE 0",
            (),
        ),
        (
            """DELETE FROM cart_items WHERE user_id=?
               AND EXISTS (SELECT 1 FROM orders WHERE order_number=?)""",
            (user["id"], order_number),
        ),
    ]
    try:
        results = await db.batch(statements)
    except Exception as exc:
        raise HTTPException(status_code=409, detail="Checkout gagal diproses; stok atau keranjang berubah. Silakan coba kembali.") from exc
    if not results or any(not result.success for result in results):
        raise HTTPException(status_code=503, detail="D1 gagal memproses checkout")

    order = await db.first("SELECT * FROM orders WHERE order_number=?", (order_number,))
    if order is None:
        raise HTTPException(status_code=409, detail="Checkout gagal: keranjang kosong atau stok berubah")
    return await _order_response(db, order)


@router.get("/orders", response_model=list[OrderResponse])
async def list_my_orders(
    user: dict = Depends(get_current_user_d1),
    db: D1Database = Depends(get_d1),
):
    rows = await db.all(
        "SELECT * FROM orders WHERE user_id=? ORDER BY created_at DESC, id DESC",
        (user["id"],),
    )
    return [await _order_response(db, row) for row in rows]


@router.get("/orders/{order_number}", response_model=OrderResponse)
async def get_my_order(
    order_number: str,
    user: dict = Depends(get_current_user_d1),
    db: D1Database = Depends(get_d1),
):
    order = await db.first(
        "SELECT * FROM orders WHERE order_number=? AND user_id=?",
        (order_number, user["id"]),
    )
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    return await _order_response(db, order)


@router.post("/orders/{order_number}/cancel", response_model=OrderResponse)
async def cancel_my_order(
    order_number: str,
    user: dict = Depends(get_current_user_d1),
    db: D1Database = Depends(get_d1),
):
    order = await db.first(
        "SELECT * FROM orders WHERE order_number=? AND user_id=?",
        (order_number, user["id"]),
    )
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    if order["status"] != "pending" or order["payment_status"] != "unpaid":
        raise HTTPException(status_code=409, detail="Only unpaid pending orders can be cancelled")
    lines = await db.all("SELECT product_id, quantity FROM order_items WHERE order_id=?", (order["id"],))
    if not lines:
        raise HTTPException(status_code=409, detail="Order has no items to restore")
    statements = [
        (
            """INSERT OR IGNORE INTO order_cancellations (order_id)
               SELECT id FROM orders
               WHERE id=? AND user_id=? AND status='pending' AND payment_status='unpaid'
                 AND NOT EXISTS (SELECT 1 FROM order_cancellations WHERE order_id=?)""",
            (order["id"], user["id"], order["id"]),
        ),
        (
            """UPDATE orders SET status='cancelled'
               WHERE id=? AND user_id=? AND status='pending' AND payment_status='unpaid'
                 AND EXISTS (SELECT 1 FROM order_cancellations
                             WHERE order_id=? AND restored_at IS NULL)""",
            (order["id"], user["id"], order["id"]),
        ),
        (
            """UPDATE seller_orders SET status='cancelled'
               WHERE order_id=? AND status='pending'
                 AND EXISTS (SELECT 1 FROM order_cancellations
                             WHERE order_id=? AND restored_at IS NULL)""",
            (order["id"], order["id"]),
        ),
    ]
    statements.append((
        """INSERT INTO order_status_history
           (order_id, from_status, to_status, changed_by_user_id, note)
           SELECT id, 'pending', 'cancelled', ?, 'Dibatalkan pembeli; stok dikembalikan'
           FROM orders WHERE id=? AND EXISTS (
               SELECT 1 FROM order_cancellations
               WHERE order_id=? AND restored_at IS NULL
           )""",
        (user["id"], order["id"], order["id"]),
    ))
    for line in lines:
        statements.append((
            """UPDATE products SET stock_quantity=stock_quantity+?
               WHERE id=? AND EXISTS (
                   SELECT 1 FROM order_cancellations
                   WHERE order_id=? AND restored_at IS NULL
               )""",
            (line["quantity"], line["product_id"], order["id"]),
        ))
    statements.append((
        """UPDATE affiliate_commissions SET status='void'
           WHERE order_id=? AND status='pending_payment'""",
        (order["id"],),
    ))
    statements.append((
        """UPDATE order_cancellations SET restored_at=strftime('%Y-%m-%dT%H:%M:%fZ','now')
           WHERE order_id=? AND restored_at IS NULL
             AND EXISTS (SELECT 1 FROM orders WHERE id=? AND status='cancelled')""",
        (order["id"], order["id"]),
    ))
    try:
        results = await db.batch(statements)
    except Exception as exc:
        raise HTTPException(status_code=409, detail="Order cancellation failed") from exc
    if not results or not results[0].success or results[0].meta.get("changes", 0) != 1:
        raise HTTPException(status_code=409, detail="Order status changed; cancellation rejected")
    updated = await db.first("SELECT * FROM orders WHERE id=?", (order["id"],))
    return await _order_response(db, updated)


@router.get("/orders/{order_number}/history")
async def get_order_status_history(
    order_number: str,
    user: dict = Depends(get_current_user_d1),
    db: D1Database = Depends(get_d1),
):
    order = await db.first(
        "SELECT id FROM orders WHERE order_number=? AND user_id=?",
        (order_number, user["id"]),
    )
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    return await db.all(
        """SELECT from_status, to_status, note, created_at
           FROM order_status_history WHERE order_id=?
           ORDER BY created_at ASC, id ASC""",
        (order["id"],),
    )


@router.post("/orders/{order_number}/confirm-delivery", response_model=OrderResponse)
async def confirm_order_delivery(
    order_number: str,
    user: dict = Depends(get_current_user_d1),
    db: D1Database = Depends(get_d1),
):
    order = await db.first(
        "SELECT * FROM orders WHERE order_number=? AND user_id=?",
        (order_number, user["id"]),
    )
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    if order["status"] != "shipped":
        raise HTTPException(status_code=409, detail="Order is not ready for delivery confirmation")
    shipments = await db.all("SELECT status FROM seller_orders WHERE order_id=?", (order["id"],))
    if not shipments or any(item["status"] not in {"shipped", "completed"} for item in shipments):
        raise HTTPException(status_code=409, detail="All seller shipments must be marked shipped first")
    results = await db.batch([
        (
            """UPDATE orders SET status='completed'
               WHERE id=? AND user_id=? AND status='shipped'
                 AND NOT EXISTS (
                     SELECT 1 FROM seller_orders
                     WHERE order_id=? AND status NOT IN ('shipped','completed')
                 )""",
            (order["id"], user["id"], order["id"]),
        ),
        (
            "UPDATE seller_orders SET status='completed' WHERE order_id=? AND status='shipped'",
            (order["id"],),
        ),
        (
            """INSERT OR IGNORE INTO buyer_point_ledger
               (user_id, points, entry_type, source_type, source_id, description)
               SELECT user_id, total_amount_idr / 1000, 'earned', 'completed_order',
                      CAST(id AS TEXT), 'Poin dari pesanan ' || order_number
               FROM orders WHERE id=? AND status='completed'
                 AND payment_status='paid' AND total_amount_idr / 1000 > 0""",
            (order["id"],),
        ),
        (
            """UPDATE affiliate_commissions SET status='payable'
               WHERE order_id=? AND status='pending_delivery'
                 AND EXISTS (SELECT 1 FROM orders WHERE id=? AND status='completed')""",
            (order["id"], order["id"]),
        ),
    ])
    if not results or results[0].meta.get("changes", 0) != 1:
        raise HTTPException(status_code=409, detail="Order has already been confirmed or changed")
    await db.run(
        """INSERT INTO order_status_history
           (order_id, from_status, to_status, changed_by_user_id, note)
           VALUES (?, 'shipped', 'completed', ?, 'Pembeli mengonfirmasi pesanan diterima')""",
        (order["id"], user["id"]),
    )
    await release_completed_order_proceeds(db, order["id"])
    updated = await db.first("SELECT * FROM orders WHERE id=?", (order["id"],))
    return await _order_response(db, updated)
