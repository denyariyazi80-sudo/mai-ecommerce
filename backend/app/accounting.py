from datetime import datetime, timezone

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.fee_models import MarketplaceFeePolicy
from app.fee_policy_helpers import calculate_marketplace_fee
from app.models import Order, SellerOrder, Store
from app.wallet_models import SellerWalletAccount, SellerWalletLedgerEntry
from app.marketplace_ledger_models import MarketplaceLedgerEntry


def record_verified_order_payment(db: Session, order: Order) -> None:
    """Create held seller proceeds and marketplace fee rows once per seller suborder."""
    rate = 100
    policy = db.get(MarketplaceFeePolicy, 1)
    if policy is not None:
        rate = policy.fee_rate_bps if policy.is_active else 0

    seller_orders = db.scalars(select(SellerOrder).where(SellerOrder.order_id == order.id)).all()
    for seller_order in seller_orders:
        if seller_order.status == "cancelled":
            continue
        existing = db.scalar(select(MarketplaceLedgerEntry).where(
            MarketplaceLedgerEntry.seller_order_id == seller_order.id
        ))
        if existing is not None:
            continue
        store = db.get(Store, seller_order.store_id)
        if store is None:
            raise ValueError("Seller store is missing for a paid order")
        fee = calculate_marketplace_fee(seller_order.total_amount_idr, rate)
        net = seller_order.total_amount_idr - fee
        wallet = db.scalar(select(SellerWalletAccount).where(SellerWalletAccount.user_id == store.owner_user_id))
        if wallet is None:
            wallet = SellerWalletAccount(user_id=store.owner_user_id)
            db.add(wallet)
            db.flush()
        recovery_offset = min(wallet.recovery_due_balance_idr, net)
        wallet.recovery_due_balance_idr -= recovery_offset
        wallet.pending_balance_idr += net - recovery_offset
        now_key = f"sale-pending-{seller_order.id}"
        db.add(SellerWalletLedgerEntry(
            wallet_account_id=wallet.id, seller_user_id=store.owner_user_id,
            entry_type="sale_pending", balance_bucket="pending", amount_idr=seller_order.total_amount_idr,
            source_type="seller_order", source_id=str(seller_order.id),
            idempotency_key=now_key, description="Hasil penjualan bersih ditahan sampai pesanan selesai",
        ))
        if recovery_offset:
            db.add(SellerWalletLedgerEntry(
                wallet_account_id=wallet.id, seller_user_id=store.owner_user_id,
                entry_type="adjustment", balance_bucket="pending", amount_idr=-recovery_offset,
                source_type="seller_order", source_id=str(seller_order.id),
                idempotency_key=f"recovery-offset-{seller_order.id}",
                description="Penahanan hasil penjualan untuk menutup kewajiban refund sebelumnya",
            ))
        if fee:
            db.add(SellerWalletLedgerEntry(
                wallet_account_id=wallet.id, seller_user_id=store.owner_user_id,
                entry_type="marketplace_fee", balance_bucket="pending", amount_idr=-fee,
                source_type="seller_order", source_id=str(seller_order.id),
                idempotency_key=f"marketplace-fee-{seller_order.id}",
                description="Komisi layanan marketplace sesuai kebijakan aktif",
            ))
        db.add(MarketplaceLedgerEntry(
            order_id=order.id, seller_order_id=seller_order.id,
            seller_user_id=store.owner_user_id, payment_method=order.payment_method,
            gross_amount_idr=seller_order.total_amount_idr,
            marketplace_fee_idr=fee, seller_net_idr=net,
            settlement_status="held", idempotency_key=f"marketplace-sale-{seller_order.id}",
        ))
    if order.status == "completed":
        release_completed_order_proceeds(db, order.id)


def release_completed_order_proceeds(db: Session, order_id: int) -> None:
    """Release seller proceeds only after verified payment and completed delivery.

    This is an internal marketplace ledger release, not a regulated escrow or a
    movement of funds held by the payment provider.
    """
    order = db.scalar(
        select(Order).where(Order.id == order_id).execution_options(populate_existing=True)
    )
    if order is None or order.payment_status != "paid" or order.status != "completed":
        return

    entries = db.scalars(select(MarketplaceLedgerEntry).where(
        MarketplaceLedgerEntry.order_id == order_id,
        MarketplaceLedgerEntry.settlement_status == "held",
    )).all()
    now = datetime.now(timezone.utc)
    for entry in entries:
        claimed = db.execute(update(MarketplaceLedgerEntry).where(
            MarketplaceLedgerEntry.id == entry.id,
            MarketplaceLedgerEntry.settlement_status == "held",
        ).values(settlement_status="released", released_at=now).execution_options(synchronize_session=False))
        if claimed.rowcount != 1:
            continue
        wallet = db.scalar(select(SellerWalletAccount).where(SellerWalletAccount.user_id == entry.seller_user_id))
        if wallet is None:
            raise ValueError("Seller wallet is missing for held proceeds")
        if wallet.pending_balance_idr < entry.seller_net_idr:
            raise ValueError("Seller pending balance is insufficient to release proceeds")
        wallet.pending_balance_idr -= entry.seller_net_idr
        wallet.available_balance_idr += entry.seller_net_idr
        db.add(SellerWalletLedgerEntry(
            wallet_account_id=wallet.id, seller_user_id=entry.seller_user_id,
            entry_type="sale_available", balance_bucket="available", amount_idr=entry.seller_net_idr,
            source_type="seller_order", source_id=str(entry.seller_order_id),
            idempotency_key=f"sale-available-{entry.seller_order_id}",
            description="Dana penjualan bersih tersedia setelah pembeli mengonfirmasi penerimaan",
        ))
