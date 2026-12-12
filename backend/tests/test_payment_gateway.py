import hashlib

from app.api.payment_gateway import _verify_notification
from app.core.config import settings


def test_midtrans_notification_signature_is_verified(monkeypatch):
    server_key = "sandbox-secret"
    monkeypatch.setattr(settings, "midtrans_server_key", server_key)
    payload = {
        "order_id": "MAI-ORDER123",
        "status_code": "200",
        "gross_amount": "125000.00",
    }
    payload["signature_key"] = hashlib.sha512(
        f"{payload['order_id']}{payload['status_code']}{payload['gross_amount']}{server_key}".encode()
    ).hexdigest()
    assert _verify_notification(payload) is True


def test_midtrans_notification_rejects_tampered_amount(monkeypatch):
    server_key = "sandbox-secret"
    monkeypatch.setattr(settings, "midtrans_server_key", server_key)
    payload = {
        "order_id": "MAI-ORDER123",
        "status_code": "200",
        "gross_amount": "125000.00",
    }
    payload["signature_key"] = hashlib.sha512(
        f"{payload['order_id']}{payload['status_code']}{payload['gross_amount']}{server_key}".encode()
    ).hexdigest()
    payload["gross_amount"] = "1.00"
    assert _verify_notification(payload) is False


def test_midtrans_notification_rejects_missing_server_key(monkeypatch):
    monkeypatch.setattr(settings, "midtrans_server_key", None)
    assert _verify_notification({"order_id": "x"}) is False


def test_expired_payment_cancels_order_and_restores_stock_once():
    from sqlalchemy import create_engine, select
    from sqlalchemy.orm import Session
    from sqlalchemy.pool import StaticPool

    from app.api.payment_gateway import _expire_unpaid_order
    from app.db import Base
    from app.models import Order, OrderItem, Product, SellerOrder
    from app.reward_campaign_models import BuyerVoucher, BuyerVoucherRedemption

    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(bind=engine)
    try:
        with Session(engine) as db:
            product = Product(store_id=1, name="Produk", slug="produk-uji", price_idr=50000, stock_quantity=7, status="active")
            db.add(product)
            db.flush()
            voucher = BuyerVoucher(code="EXPIRE10", title="Voucher uji", points_cost=10, discount_type="fixed", discount_value=10000, min_spend_idr=0, stock_quantity=1, is_active=True)
            db.add(voucher)
            db.flush()
            redemption = BuyerVoucherRedemption(user_id=1, voucher_id=voucher.id, redemption_code="RV-EXPIRE123456", points_spent=10, status="used")
            db.add(redemption)
            db.flush()
            order = Order(user_id=1, order_number="MAI-EXPIRE-001", status="pending", payment_status="unpaid", payment_method="bank_transfer", total_amount_idr=100000, shipping_address="Alamat uji lengkap", voucher_redemption_id=redemption.id)
            db.add(order)
            db.flush()
            seller_order = SellerOrder(order_id=order.id, store_id=1, status="pending", total_amount_idr=100000)
            db.add(seller_order)
            db.flush()
            db.add(OrderItem(order_id=order.id, seller_order_id=seller_order.id, product_id=product.id, store_id=1, product_name="Produk", unit_price_idr=50000, quantity=2))
            db.commit()

            assert _expire_unpaid_order(db, order) is True
            db.refresh(product)
            db.refresh(order)
            db.refresh(seller_order)
            assert order.status == "cancelled"
            assert seller_order.status == "cancelled"
            assert product.stock_quantity == 9
            db.refresh(redemption)
            assert redemption.status == "issued"
            assert _expire_unpaid_order(db, order) is False
            db.refresh(product)
            assert product.stock_quantity == 9
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()

def test_midtrans_notification_rejects_malformed_json(client):
    response = client.post(
        "/api/v1/payments/midtrans/notification",
        content="{not-json",
        headers={"Content-Type": "application/json"},
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Invalid JSON payment notification body"


def test_verified_midtrans_notification_records_held_seller_proceeds_once(client, monkeypatch):
    from sqlalchemy import select

    from app.db import get_db
    from app.marketplace_ledger_models import MarketplaceLedgerEntry
    from app.models import Order, SellerOrder, Store, User
    from app.wallet_models import SellerWalletAccount

    server_key = "sandbox-webhook-secret"
    monkeypatch.setattr(settings, "midtrans_server_key", server_key)

    generator = __import__("app.main", fromlist=["app"]).app.dependency_overrides[get_db]()
    db = next(generator)
    try:
        seller = User(
            email="midtrans-seller@example.com",
            username="midtrans_seller",
            full_name="Midtrans Seller",
            password_hash="not-a-real-password-hash",
            role="seller",
            status="active",
        )
        buyer = User(
            email="midtrans-buyer@example.com",
            username="midtrans_buyer",
            full_name="Midtrans Buyer",
            password_hash="not-a-real-password-hash",
            role="buyer",
            status="active",
        )
        db.add_all([seller, buyer])
        db.flush()
        store = Store(owner_user_id=seller.id, name="Midtrans Store", slug="midtrans-store")
        db.add(store)
        db.flush()
        order = Order(
            user_id=buyer.id,
            order_number="MAI-MIDTRANS-HOOK-001",
            status="processing",
            payment_status="unpaid",
            payment_method="qris",
            total_amount_idr=100_000,
            shipping_address="Alamat pengiriman pengujian",
        )
        db.add(order)
        db.flush()
        seller_order = SellerOrder(
            order_id=order.id,
            store_id=store.id,
            status="processing",
            total_amount_idr=100_000,
        )
        db.add(seller_order)
        db.commit()
        order_id = order.id
        seller_id = seller.id
    finally:
        generator.close()

    payload = {
        "order_id": "MAI-MIDTRANS-HOOK-001",
        "status_code": "200",
        "gross_amount": "100000.00",
        "transaction_status": "settlement",
        "fraud_status": "accept",
    }
    payload["signature_key"] = hashlib.sha512(
        f"{payload['order_id']}{payload['status_code']}{payload['gross_amount']}{server_key}".encode()
    ).hexdigest()

    first = client.post("/api/v1/payments/midtrans/notification", json=payload)
    assert first.status_code == 200
    assert first.json() == {"status": "ok"}

    generator = __import__("app.main", fromlist=["app"]).app.dependency_overrides[get_db]()
    db = next(generator)
    try:
        order = db.get(Order, order_id)
        wallet = db.scalar(select(SellerWalletAccount).where(SellerWalletAccount.user_id == seller_id))
        entries = db.scalars(select(MarketplaceLedgerEntry).where(MarketplaceLedgerEntry.order_id == order_id)).all()
        assert order.payment_status == "paid"
        assert wallet is not None
        assert wallet.pending_balance_idr == 99_000
        assert wallet.available_balance_idr == 0
        assert len(entries) == 1
        assert entries[0].settlement_status == "held"
        assert entries[0].seller_net_idr == 99_000
    finally:
        generator.close()

    repeated = client.post("/api/v1/payments/midtrans/notification", json=payload)
    assert repeated.status_code == 200

    generator = __import__("app.main", fromlist=["app"]).app.dependency_overrides[get_db]()
    db = next(generator)
    try:
        wallet = db.scalar(select(SellerWalletAccount).where(SellerWalletAccount.user_id == seller_id))
        entries = db.scalars(select(MarketplaceLedgerEntry).where(MarketplaceLedgerEntry.order_id == order_id)).all()
        assert wallet.pending_balance_idr == 99_000
        assert len(entries) == 1
    finally:
        generator.close()
