import hashlib
import hmac
from decimal import Decimal, InvalidOperation
from datetime import datetime, timezone

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.accounting import record_verified_order_payment
from app.affiliate_commissions import mark_order_commissions_paid
from app.core.config import settings
from app.db import get_db
from app.dependencies import get_current_user
from app.models import Order, OrderItem, OrderStatusHistory, Product, SellerOrder, User
from app.ad_monetization_models import AdvertiserCampaign
from app.reward_campaign_models import BuyerVoucherRedemption
from app.affiliate_commissions import void_unpaid_order_commissions

router = APIRouter(tags=["payment gateway"])

PAYMENT_CHANNELS = {
    "qris": ["qris"],
    "ewallet": ["gopay", "shopeepay"],
    "bank_transfer": ["bank_transfer"],
}


def _midtrans_base_url() -> str:
    return "https://app.midtrans.com" if settings.midtrans_is_production else "https://app.sandbox.midtrans.com"


def _verify_notification(payload: dict) -> bool:
    server_key = settings.midtrans_server_key
    if not server_key:
        return False
    order_id = str(payload.get("order_id", ""))
    status_code = str(payload.get("status_code", ""))
    gross_amount = str(payload.get("gross_amount", ""))
    supplied = str(payload.get("signature_key", ""))
    if not all((order_id, status_code, gross_amount, supplied)):
        return False
    expected = hashlib.sha512(f"{order_id}{status_code}{gross_amount}{server_key}".encode()).hexdigest()
    return hmac.compare_digest(expected, supplied)


@router.post("/orders/{order_number}/payment-gateway")
async def create_payment_gateway_session(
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
    if order.payment_method == "cod":
        raise HTTPException(status_code=409, detail="COD orders do not use an online payment gateway")
    if order.payment_method not in PAYMENT_CHANNELS:
        raise HTTPException(status_code=409, detail="Unsupported payment method")
    if order.status != "pending" or order.payment_status != "unpaid":
        raise HTTPException(status_code=409, detail="Order is not awaiting payment")
    if not settings.midtrans_server_key:
        raise HTTPException(status_code=503, detail="Payment gateway belum dikonfigurasi. Lengkapi kredensial Midtrans Sandbox/Production terlebih dahulu.")
    payload = {
        "transaction_details": {
            "order_id": order.order_number,
            "gross_amount": order.total_amount_idr,
        },
        "enabled_payments": PAYMENT_CHANNELS[order.payment_method],
        "customer_details": {
            "first_name": current_user.full_name[:50] or "Pembeli",
            "email": current_user.email,
            "phone": current_user.phone or "",
        },
        "callbacks": {
            "finish": settings.payment_finish_url,
        },
        "expiry": {"unit": "minutes", "duration": 60},
    }
    try:
        async with httpx.AsyncClient(timeout=20.0) as client:
            response = await client.post(
                f"{_midtrans_base_url()}/snap/v1/transactions",
                json=payload,
                auth=(settings.midtrans_server_key, ""),
                headers={"Accept": "application/json", "Content-Type": "application/json"},
            )
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail="Tidak dapat menghubungi payment gateway. Silakan coba lagi.") from exc
    if response.status_code >= 400:
        raise HTTPException(status_code=502, detail="Payment gateway menolak pembuatan sesi pembayaran. Periksa aktivasi metode dan kredensial merchant.")
    data = response.json()
    token = data.get("token")
    redirect_url = data.get("redirect_url")
    if not token or not redirect_url:
        raise HTTPException(status_code=502, detail="Respons payment gateway tidak lengkap")
    return {
        "order_number": order.order_number,
        "payment_method": order.payment_method,
        "snap_token": token,
        "redirect_url": redirect_url,
        "environment": "production" if settings.midtrans_is_production else "sandbox",
    }


def _expire_unpaid_order(db: Session, order: Order) -> bool:
    """Cancel an expired unpaid order once and release its reserved inventory."""
    claimed = db.execute(
        update(Order)
        .where(Order.id == order.id, Order.status == "pending", Order.payment_status == "unpaid")
        .values(status="cancelled")
        .execution_options(synchronize_session=False)
    )
    if claimed.rowcount != 1:
        return False

    seller_orders = db.scalars(select(SellerOrder).where(SellerOrder.order_id == order.id)).all()
    if not seller_orders or any(item.status != "pending" for item in seller_orders):
        db.rollback()
        return False
    claimed_sellers = db.execute(
        update(SellerOrder)
        .where(SellerOrder.order_id == order.id, SellerOrder.status == "pending")
        .values(status="cancelled")
        .execution_options(synchronize_session=False)
    )
    if claimed_sellers.rowcount != len(seller_orders):
        db.rollback()
        return False

    lines = db.scalars(select(OrderItem).where(OrderItem.order_id == order.id)).all()
    for line in lines:
        restored = db.execute(
            update(Product)
            .where(Product.id == line.product_id)
            .values(stock_quantity=Product.stock_quantity + line.quantity)
            .execution_options(synchronize_session=False)
        )
        if restored.rowcount != 1:
            db.rollback()
            return False

    if order.voucher_redemption_id is not None:
        db.execute(
            update(BuyerVoucherRedemption)
            .where(
                BuyerVoucherRedemption.id == order.voucher_redemption_id,
                BuyerVoucherRedemption.status == "used",
            )
            .values(status="issued")
            .execution_options(synchronize_session=False)
        )
    void_unpaid_order_commissions(db, order.id)
    db.add(OrderStatusHistory(
        order_id=order.id,
        from_status="pending",
        to_status="cancelled",
        changed_by_user_id=None,
        note="Pembayaran online kedaluwarsa/dibatalkan; stok dan voucher dikembalikan",
    ))
    db.commit()
    return True

@router.post("/payments/midtrans/notification", include_in_schema=True)
async def midtrans_notification(request: Request, db: Session = Depends(get_db)):
    try:
        payload = await request.json()
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Invalid JSON payment notification body") from exc
    if not isinstance(payload, dict) or not _verify_notification(payload):
        raise HTTPException(status_code=401, detail="Invalid payment notification signature")
    notified_order_id = str(payload.get("order_id", ""))
    if notified_order_id.startswith("RAD-"):
        campaign = db.scalar(select(AdvertiserCampaign).where(AdvertiserCampaign.payment_order_id == notified_order_id))
        if campaign is None:
            raise HTTPException(status_code=404, detail="Advertiser campaign not found")
        try:
            notified_amount = Decimal(str(payload.get("gross_amount", "0")))
        except (InvalidOperation, TypeError, ValueError):
            raise HTTPException(status_code=422, detail="Invalid notification amount")
        if not notified_amount.is_finite() or notified_amount != Decimal(campaign.budget_idr):
            raise HTTPException(status_code=409, detail="Notification amount does not match advertiser campaign total")
        transaction_status = str(payload.get("transaction_status", "")).lower()
        fraud_status = str(payload.get("fraud_status", "")).lower()
        if transaction_status in {"settlement", "capture"} and (transaction_status == "settlement" or fraud_status == "accept"):
            if campaign.payment_status == "unpaid":
                campaign.payment_status = "paid"
                campaign.status = "pending_review"
                campaign.paid_at = datetime.now(timezone.utc)
                db.commit()
        elif transaction_status in {"expire", "cancel", "deny"} and campaign.payment_status == "unpaid":
            campaign.payment_status = "failed"
            campaign.status = "payment_failed"
            db.commit()
        return {"status": "ok"}
    order = db.scalar(select(Order).where(Order.order_number == str(payload.get("order_id", ""))))
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    if order.payment_method not in PAYMENT_CHANNELS:
        raise HTTPException(status_code=409, detail="Notification does not belong to an online payment order")
    try:
        notified_amount = Decimal(str(payload.get("gross_amount", "0")))
    except (InvalidOperation, TypeError, ValueError):
        raise HTTPException(status_code=422, detail="Invalid notification amount")
    if not notified_amount.is_finite() or notified_amount != Decimal(order.total_amount_idr):
        raise HTTPException(status_code=409, detail="Notification amount does not match order total")
    transaction_status = str(payload.get("transaction_status", "")).lower()
    fraud_status = str(payload.get("fraud_status", "")).lower()
    if transaction_status in {"expire", "cancel"}:
        _expire_unpaid_order(db, order)
    elif transaction_status in {"settlement", "capture"} and (transaction_status == "settlement" or fraud_status == "accept"):
        claimed = db.execute(
            update(Order)
            .where(Order.id == order.id, Order.payment_status == "unpaid", Order.status.in_(["pending", "processing"]), Order.payment_method.in_(PAYMENT_CHANNELS))
            .values(payment_status="paid")
            .execution_options(synchronize_session=False)
        )
        if claimed.rowcount == 1:
            record_verified_order_payment(db, order)
            mark_order_commissions_paid(db, order.id)
            db.commit()
        else:
            db.rollback()
    return {"status": "ok"}
