"""D1-native seller order fulfilment routes."""
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException

from app.d1 import D1Database, get_d1
from app.d1_dependencies import get_current_user_d1
from app.schemas import OrderItemResponse, SellerOrderResponse, SellerOrderStatusUpdate, SellerShipmentUpdate

router = APIRouter(prefix="/seller", tags=["D1 seller order fulfilment"])


async def _seller_store(db: D1Database, user: dict) -> dict:
    if user["role"] != "seller":
        raise HTTPException(status_code=403, detail="Approved seller access is required")
    store = await db.first("SELECT * FROM stores WHERE owner_user_id=? AND status='active'", (user["id"],))
    if store is None:
        raise HTTPException(status_code=403, detail="An active seller store is required")
    return store


async def _serialize(db: D1Database, row: dict) -> SellerOrderResponse:
    order = await db.first("SELECT * FROM orders WHERE id=?", (row["order_id"],))
    lines = await db.all(
        """SELECT product_id, store_id, product_name, unit_price_idr, quantity
           FROM order_items WHERE seller_order_id=? ORDER BY id""",
        (row["id"],),
    )
    return SellerOrderResponse(
        seller_order_id=row["id"],
        order_number=order["order_number"],
        store_id=row["store_id"],
        status=row["status"],
        total_amount_idr=row["total_amount_idr"],
        shipping_address=order["shipping_address"],
        payment_method=order["payment_method"],
        payment_status=order["payment_status"],
        courier_name=row["courier_name"],
        tracking_number=row["tracking_number"],
        shipped_at=row["shipped_at"],
        items=[OrderItemResponse(**line) for line in lines],
    )


@router.get("/orders", response_model=list[SellerOrderResponse])
async def list_seller_orders(
    user: dict = Depends(get_current_user_d1),
    db: D1Database = Depends(get_d1),
):
    store = await _seller_store(db, user)
    rows = await db.all(
        "SELECT * FROM seller_orders WHERE store_id=? ORDER BY created_at DESC",
        (store["id"],),
    )
    return [await _serialize(db, row) for row in rows]


@router.patch("/orders/{seller_order_id}/shipment", response_model=SellerOrderResponse)
async def update_seller_shipment(
    seller_order_id: int,
    payload: SellerShipmentUpdate,
    user: dict = Depends(get_current_user_d1),
    db: D1Database = Depends(get_d1),
):
    store = await _seller_store(db, user)
    row = await db.first(
        "SELECT * FROM seller_orders WHERE id=? AND store_id=?",
        (seller_order_id, store["id"]),
    )
    if row is None:
        raise HTTPException(status_code=404, detail="Seller order not found")
    if row["status"] not in {"pending", "processing"}:
        raise HTTPException(status_code=409, detail="Shipment details can only be changed before shipping")
    await db.run(
        """UPDATE seller_orders SET courier_name=?, tracking_number=?
           WHERE id=? AND store_id=? AND status IN ('pending','processing')""",
        (payload.courier_name.strip(), payload.tracking_number.strip(), seller_order_id, store["id"]),
    )
    updated = await db.first("SELECT * FROM seller_orders WHERE id=?", (seller_order_id,))
    return await _serialize(db, updated)


@router.patch("/orders/{seller_order_id}/status", response_model=SellerOrderResponse)
async def update_seller_order_status(
    seller_order_id: int,
    payload: SellerOrderStatusUpdate,
    user: dict = Depends(get_current_user_d1),
    db: D1Database = Depends(get_d1),
):
    store = await _seller_store(db, user)
    row = await db.first(
        """SELECT so.*, o.payment_method, o.payment_status, o.status AS order_status
           FROM seller_orders so JOIN orders o ON o.id=so.order_id
           WHERE so.id=? AND so.store_id=?""",
        (seller_order_id, store["id"]),
    )
    if row is None:
        raise HTTPException(status_code=404, detail="Seller order not found")
    if payload.status == "cancelled":
        raise HTTPException(status_code=409, detail="Seller cannot cancel an individual seller order")
    transitions = {
        "pending": {"processing"},
        "processing": {"shipped"},
        "shipped": set(),
        "completed": set(),
        "cancelled": set(),
    }
    if payload.status not in transitions.get(row["status"], set()):
        raise HTTPException(status_code=409, detail=f"Cannot change seller order from {row['status']} to {payload.status}")
    if payload.status == "processing" and row["payment_method"] != "cod" and row["payment_status"] != "paid":
        raise HTTPException(status_code=409, detail="Payment must be verified before fulfilment")
    shipped_at = datetime.now(timezone.utc).isoformat() if payload.status == "shipped" else row["shipped_at"]
    if payload.status == "shipped" and (not row["courier_name"] or not row["tracking_number"]):
        raise HTTPException(status_code=409, detail="Add courier and tracking number before shipping")

    result = await db.run(
        """UPDATE seller_orders SET status=?, shipped_at=?
           WHERE id=? AND store_id=? AND status=?""",
        (payload.status, shipped_at, seller_order_id, store["id"], row["status"]),
    )
    if result.meta.get("changes", 0) != 1:
        raise HTTPException(status_code=409, detail="Seller order status changed; refresh and retry")

    parent_previous_status = row["order_status"]
    siblings = await db.all(
        "SELECT status FROM seller_orders WHERE order_id=?",
        (row["order_id"],),
    )
    statuses = [item["status"] for item in siblings]
    if statuses and all(value in {"completed", "cancelled"} for value in statuses):
        parent_status = "completed"
    elif statuses and all(value in {"shipped", "completed", "cancelled"} for value in statuses):
        parent_status = "shipped"
    elif "processing" in statuses:
        parent_status = "processing"
    else:
        parent_status = "pending"
    await db.batch([
        (
            "UPDATE orders SET status=? WHERE id=? AND status NOT IN ('cancelled','completed')",
            (parent_status, row["order_id"]),
        ),
        (
            """INSERT INTO order_status_history
               (order_id, from_status, to_status, changed_by_user_id, note)
               SELECT ?, ?, ?, ?, ?
               WHERE ? <> ?""",
            (
                row["order_id"], parent_previous_status, parent_status, user["id"],
                f"Status diperbarui seller toko {store['name']}",
                parent_status, parent_previous_status,
            ),
        ),
    ])
    updated = await db.first("SELECT * FROM seller_orders WHERE id=?", (seller_order_id,))
    return await _serialize(db, updated)
