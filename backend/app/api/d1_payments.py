"""D1-native Midtrans Snap session and signed notification endpoints."""
import hashlib
import hmac
from decimal import Decimal, InvalidOperation

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request

from app.core.config import settings
from app.d1 import D1Database, get_d1
from app.d1_dependencies import get_current_user_d1
from app.d1_accounting import record_verified_order_payment

router = APIRouter(tags=["D1 payment gateway"])

PAYMENT_CHANNELS = {
    "qris": ["qris"],
    "ewallet": ["gopay", "shopeepay"],
    "bank_transfer": ["bank_transfer"],
}


def _verify_notification(payload: dict) -> bool:
    key = settings.midtrans_server_key
    if not key:
        return False
    fields = [str(payload.get(name, "")) for name in ("order_id", "status_code", "gross_amount", "signature_key")]
    if not all(fields):
        return False
    order_id, status_code, gross_amount, supplied = fields
    expected = hashlib.sha512(f"{order_id}{status_code}{gross_amount}{key}".encode()).hexdigest()
    return hmac.compare_digest(expected, supplied)


def _midtrans_url() -> str:
    return "https://app.midtrans.com" if settings.midtrans_is_production else "https://app.sandbox.midtrans.com"


@router.post("/orders/{order_number}/payment-gateway")
async def create_payment_session(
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
    if order["payment_method"] == "cod" or order["payment_method"] not in PAYMENT_CHANNELS:
        raise HTTPException(status_code=409, detail="This order does not use online payment")
    if order["status"] != "pending" or order["payment_status"] != "unpaid":
        raise HTTPException(status_code=409, detail="Order is not awaiting payment")
    if not settings.midtrans_server_key:
        raise HTTPException(status_code=503, detail="Payment gateway credentials are not configured")
    payload = {
        "transaction_details": {"order_id": order["order_number"], "gross_amount": order["total_amount_idr"]},
        "enabled_payments": PAYMENT_CHANNELS[order["payment_method"]],
        "customer_details": {
            "first_name": user["full_name"][:50] or "Pembeli",
            "email": user["email"],
            "phone": user.get("phone") or "",
        },
        "callbacks": {"finish": settings.payment_finish_url},
        "expiry": {"unit": "minutes", "duration": 60},
    }
    try:
        async with httpx.AsyncClient(timeout=20) as client:
            response = await client.post(
                f"{_midtrans_url()}/snap/v1/transactions",
                json=payload,
                auth=(settings.midtrans_server_key, ""),
                headers={"Accept": "application/json", "Content-Type": "application/json"},
            )
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail="Payment gateway connection failed") from exc
    if response.status_code >= 400:
        raise HTTPException(status_code=502, detail="Payment gateway rejected the transaction")
    data = response.json()
    if not data.get("token") or not data.get("redirect_url"):
        raise HTTPException(status_code=502, detail="Payment gateway response is incomplete")
    return {
        "order_number": order["order_number"],
        "payment_method": order["payment_method"],
        "snap_token": data["token"],
        "redirect_url": data["redirect_url"],
        "environment": "production" if settings.midtrans_is_production else "sandbox",
    }


@router.post("/payments/midtrans/notification")
async def midtrans_notification(request: Request, db: D1Database = Depends(get_d1)):
    try:
        payload = await request.json()
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Invalid JSON payment notification") from exc
    if not isinstance(payload, dict) or not _verify_notification(payload):
        raise HTTPException(status_code=401, detail="Invalid payment notification signature")
    order = await db.first(
        "SELECT * FROM orders WHERE order_number=?",
        (str(payload.get("order_id", "")),),
    )
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    if order["payment_method"] not in PAYMENT_CHANNELS:
        raise HTTPException(status_code=409, detail="Notification is not for an online payment")
    try:
        amount = Decimal(str(payload.get("gross_amount", "0")))
    except (InvalidOperation, TypeError, ValueError) as exc:
        raise HTTPException(status_code=422, detail="Invalid notification amount") from exc
    if not amount.is_finite() or amount != Decimal(order["total_amount_idr"]):
        raise HTTPException(status_code=409, detail="Notification amount does not match order total")

    tx_status = str(payload.get("transaction_status", "")).lower()
    fraud_status = str(payload.get("fraud_status", "")).lower()
    if tx_status in {"settlement", "capture"} and (tx_status == "settlement" or fraud_status == "accept"):
        result = await db.run(
            """UPDATE orders SET payment_status='paid'
               WHERE id=? AND payment_status='unpaid'
                 AND status IN ('pending','processing')""",
            (order["id"],),
        )
        # Duplicate or out-of-order notifications are acknowledged idempotently.
        if result.meta.get("changes", 0) == 1 or order["payment_status"] == "paid":
            # Re-run the idempotent accounting writer for duplicate callbacks.
            # This repairs a partial failure after the order was marked paid,
            # without creating duplicate wallet or marketplace ledger entries.
            paid_order = await db.first("SELECT * FROM orders WHERE id=?", (order["id"],))
            await record_verified_order_payment(db, paid_order)
            await db.run(
                "UPDATE affiliate_commissions SET status='pending_delivery' WHERE order_id=? AND status='pending_payment'",
                (order["id"],),
            )
            return {"status": "paid"}
    elif tx_status in {"expire", "cancel"}:
        # Stock release is handled by the explicit order-cancel/expiry workflow;
        # do not release inventory on an unverified state transition here.
        return {"status": "pending_expiry_review"}
    return {"status": "ok"}
