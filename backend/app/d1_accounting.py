"""Idempotent D1 marketplace settlement and seller wallet accounting."""
from app.d1 import D1Database


async def record_verified_order_payment(db: D1Database, order: dict) -> None:
    seller_orders = await db.all(
        """SELECT so.id AS seller_order_id, so.store_id, so.total_amount_idr,
                  s.owner_user_id AS seller_user_id
           FROM seller_orders so JOIN stores s ON s.id=so.store_id
           WHERE so.order_id=? AND so.status!='cancelled'""",
        (order["id"],),
    )
    policy = await db.first("SELECT fee_rate_bps, is_active FROM marketplace_fee_policies WHERE id=1")
    rate = int(policy["fee_rate_bps"]) if policy and policy["is_active"] else 0
    statements = []
    for item in seller_orders:
        gross = int(item["total_amount_idr"])
        fee = (gross * rate + 5000) // 10000
        net = gross - fee
        seller_id = item["seller_user_id"]
        seller_order_id = item["seller_order_id"]
        wallet_before = await db.first(
            "SELECT recovery_due_balance_idr FROM seller_wallet_accounts WHERE user_id=?",
            (seller_id,),
        )
        recovery_offset = min(int(wallet_before["recovery_due_balance_idr"]), net) if wallet_before else 0
        sale_key = f"sale-pending-{seller_order_id}"
        statements.extend([
            (
                "INSERT OR IGNORE INTO seller_wallet_accounts(user_id) VALUES (?)",
                (seller_id,),
            ),
            (
                """INSERT OR IGNORE INTO marketplace_ledger_entries
                   (order_id,seller_order_id,seller_user_id,payment_method,gross_amount_idr,
                    marketplace_fee_idr,seller_net_idr,recovery_offset_idr,settlement_status,idempotency_key)
                   VALUES (?,?,?,?,?,?,?,?,'held',?)""",
                (order["id"], seller_order_id, seller_id, order["payment_method"],
                 gross, fee, net, recovery_offset, f"marketplace-sale-{seller_order_id}"),
            ),
            (
                """UPDATE seller_wallet_accounts
                   SET pending_balance_idr=pending_balance_idr+?,
                       recovery_due_balance_idr=recovery_due_balance_idr-?,
                       updated_at=strftime('%Y-%m-%dT%H:%M:%fZ','now')
                   WHERE user_id=? AND EXISTS (
                       SELECT 1 FROM marketplace_ledger_entries
                       WHERE seller_order_id=? AND settlement_status='held'
                   ) AND NOT EXISTS (
                       SELECT 1 FROM seller_wallet_ledger WHERE idempotency_key=?
                   )""",
                (net - recovery_offset, recovery_offset, seller_id, seller_order_id, sale_key),
            ),
            (
                """INSERT OR IGNORE INTO seller_wallet_ledger
                   (wallet_account_id,seller_user_id,entry_type,balance_bucket,amount_idr,
                    source_type,source_id,idempotency_key,description)
                   SELECT id,?,'sale_pending','pending',?,'seller_order',?,?,?
                   FROM seller_wallet_accounts WHERE user_id=? AND EXISTS (
                       SELECT 1 FROM marketplace_ledger_entries WHERE seller_order_id=?
                   )""",
                (seller_id, gross, str(seller_order_id), sale_key,
                 "Hasil penjualan ditahan sampai pesanan selesai", seller_id, seller_order_id),
            ),
        ])
        if fee:
            statements.append((
                """INSERT OR IGNORE INTO seller_wallet_ledger
                   (wallet_account_id,seller_user_id,entry_type,balance_bucket,amount_idr,
                    source_type,source_id,idempotency_key,description)
                   SELECT id,?,'marketplace_fee','pending',?,'seller_order',?,?,?
                   FROM seller_wallet_accounts WHERE user_id=?""",
                (seller_id, -fee, str(seller_order_id), f"marketplace-fee-{seller_order_id}",
                 "Biaya layanan marketplace sesuai kebijakan aktif", seller_id),
            ))
        statements.append((
            """INSERT OR IGNORE INTO seller_wallet_ledger
               (wallet_account_id,seller_user_id,entry_type,balance_bucket,amount_idr,
                source_type,source_id,idempotency_key,description)
               SELECT id,?,'adjustment','pending',?,
                      'seller_order',?,?,?
               FROM seller_wallet_accounts WHERE user_id=? AND ?>0""",
            (seller_id, -recovery_offset, str(seller_order_id), f"recovery-offset-{seller_order_id}",
             "Penahanan hasil penjualan untuk kewajiban pemulihan", seller_id, recovery_offset),
        ))
    if statements:
        await db.batch(statements)


async def release_completed_order_proceeds(db: D1Database, order_id: int) -> None:
    entries = await db.all(
        "SELECT * FROM marketplace_ledger_entries WHERE order_id=? AND settlement_status='held'",
        (order_id,),
    )
    statements = []
    for entry in entries:
        seller_id = entry["seller_user_id"]
        seller_order_id = entry["seller_order_id"]
        net = entry["seller_net_idr"] - int(entry["recovery_offset_idr"] or 0)
        statements.extend([
            (
                """UPDATE marketplace_ledger_entries
                   SET settlement_status='released', released_at=strftime('%Y-%m-%dT%H:%M:%fZ','now')
                   WHERE id=? AND settlement_status='held'""",
                (entry["id"],),
            ),
            (
                """UPDATE seller_wallet_accounts
                   SET pending_balance_idr=pending_balance_idr-?,
                       available_balance_idr=available_balance_idr+?,
                       updated_at=strftime('%Y-%m-%dT%H:%M:%fZ','now')
                   WHERE user_id=? AND pending_balance_idr>=?
                     AND EXISTS (SELECT 1 FROM marketplace_ledger_entries
                                 WHERE id=? AND settlement_status='released')
                     AND NOT EXISTS (SELECT 1 FROM seller_wallet_ledger
                                     WHERE idempotency_key=?)""",
                (net, net, seller_id, net, entry["id"], f"sale-available-{seller_order_id}"),
            ),
            (
                """INSERT OR IGNORE INTO seller_wallet_ledger
                   (wallet_account_id,seller_user_id,entry_type,balance_bucket,amount_idr,
                    source_type,source_id,idempotency_key,description)
                   SELECT id,?,'sale_available','available',?,'seller_order',?,?,?
                   FROM seller_wallet_accounts WHERE user_id=?""",
                (seller_id, net, str(seller_order_id), f"sale-available-{seller_order_id}",
                 "Hasil penjualan tersedia setelah konfirmasi penerimaan", seller_id),
            ),
        ])
    if statements:
        await db.batch(statements)
