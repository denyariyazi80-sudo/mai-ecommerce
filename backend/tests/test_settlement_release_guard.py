def test_held_seller_proceeds_release_only_after_paid_and_completed():
    from sqlalchemy import create_engine, select
    from sqlalchemy.orm import Session
    from sqlalchemy.pool import StaticPool

    from app.accounting import release_completed_order_proceeds
    from app.db import Base
    from app.marketplace_ledger_models import MarketplaceLedgerEntry
    from app.models import Order, SellerOrder, Store, User
    from app.wallet_models import SellerWalletAccount

    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(bind=engine)
    try:
        with Session(engine) as db:
            seller = User(
                email="settlement-seller@example.com",
                username="settlement_seller",
                full_name="Settlement Seller",
                password_hash="not-a-real-password-hash",
                role="seller",
            )
            buyer = User(
                email="settlement-buyer@example.com",
                username="settlement_buyer",
                full_name="Settlement Buyer",
                password_hash="not-a-real-password-hash",
                role="buyer",
            )
            db.add_all([seller, buyer])
            db.flush()
            store = Store(owner_user_id=seller.id, name="Settlement Store", slug="settlement-store")
            db.add(store)
            db.flush()
            order = Order(
                user_id=buyer.id,
                order_number="MAI-SETTLEMENT-001",
                status="completed",
                payment_status="unpaid",
                payment_method="qris",
                total_amount_idr=100_000,
                shipping_address="Alamat pengiriman untuk pengujian",
            )
            db.add(order)
            db.flush()
            seller_order = SellerOrder(
                order_id=order.id, store_id=store.id, status="completed",
                total_amount_idr=100_000,
            )
            db.add(seller_order)
            db.flush()
            wallet = SellerWalletAccount(
                user_id=seller.id, pending_balance_idr=97_000,
                available_balance_idr=0, reserved_balance_idr=0,
            )
            db.add(wallet)
            db.flush()
            entry = MarketplaceLedgerEntry(
                order_id=order.id,
                seller_order_id=seller_order.id,
                seller_user_id=seller.id,
                payment_method="qris",
                gross_amount_idr=100_000,
                marketplace_fee_idr=3_000,
                seller_net_idr=97_000,
                settlement_status="held",
                idempotency_key="marketplace-sale-test-001",
            )
            db.add(entry)
            db.commit()

            # Delivery confirmation alone must never release an unpaid order.
            release_completed_order_proceeds(db, order.id)
            db.commit()
            db.refresh(wallet)
            db.refresh(entry)
            assert wallet.pending_balance_idr == 97_000
            assert wallet.available_balance_idr == 0
            assert entry.settlement_status == "held"

            order.payment_status = "paid"
            db.commit()
            release_completed_order_proceeds(db, order.id)
            db.commit()
            db.refresh(wallet)
            db.refresh(entry)
            assert wallet.pending_balance_idr == 0
            assert wallet.available_balance_idr == 97_000
            assert entry.settlement_status == "released"

            # Repeated callbacks/requests are idempotent.
            release_completed_order_proceeds(db, order.id)
            db.refresh(wallet)
            assert wallet.available_balance_idr == 97_000
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()
