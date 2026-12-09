-- RAMEIN Cloudflare D1 migration 0002: marketplace foundation.
-- Mirrors the current SQLAlchemy core model fields; D1-native API routes are
-- added separately and must use atomic batches for checkout/stock operations.

PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS stores (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    owner_user_id INTEGER NOT NULL UNIQUE REFERENCES users(id) ON DELETE RESTRICT,
    name TEXT NOT NULL CHECK (length(name) BETWEEN 2 AND 160),
    slug TEXT NOT NULL UNIQUE CHECK (length(slug) BETWEEN 3 AND 180),
    description TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'active',
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
);
CREATE INDEX IF NOT EXISTS ix_stores_owner_user_id ON stores(owner_user_id);
CREATE INDEX IF NOT EXISTS ix_stores_slug ON stores(slug);

CREATE TABLE IF NOT EXISTS products (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    store_id INTEGER NOT NULL REFERENCES stores(id) ON DELETE RESTRICT,
    name TEXT NOT NULL CHECK (length(name) BETWEEN 2 AND 180),
    slug TEXT NOT NULL UNIQUE CHECK (length(slug) BETWEEN 3 AND 200),
    description TEXT NOT NULL DEFAULT '',
    image_url TEXT,
    category_name TEXT NOT NULL DEFAULT 'Umum',
    price_idr INTEGER NOT NULL CHECK (price_idr > 0),
    stock_quantity INTEGER NOT NULL DEFAULT 0 CHECK (stock_quantity >= 0),
    status TEXT NOT NULL DEFAULT 'draft',
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
);
CREATE INDEX IF NOT EXISTS ix_products_store_id ON products(store_id);
CREATE INDEX IF NOT EXISTS ix_products_slug ON products(slug);
CREATE INDEX IF NOT EXISTS ix_products_status ON products(status);

CREATE TABLE IF NOT EXISTS cart_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    product_id INTEGER NOT NULL REFERENCES products(id) ON DELETE CASCADE,
    quantity INTEGER NOT NULL DEFAULT 1 CHECK (quantity BETWEEN 1 AND 100),
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    UNIQUE(user_id, product_id)
);
CREATE INDEX IF NOT EXISTS ix_cart_items_user_id ON cart_items(user_id);
CREATE INDEX IF NOT EXISTS ix_cart_items_product_id ON cart_items(product_id);

CREATE TABLE IF NOT EXISTS orders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    order_number TEXT NOT NULL UNIQUE,
    status TEXT NOT NULL DEFAULT 'pending',
    payment_status TEXT NOT NULL DEFAULT 'unpaid',
    payment_method TEXT NOT NULL DEFAULT 'bank_transfer'
        CHECK (payment_method IN ('qris', 'bank_transfer', 'ewallet', 'cod')),
    total_amount_idr INTEGER NOT NULL CHECK (total_amount_idr >= 0),
    subtotal_amount_idr INTEGER NOT NULL DEFAULT 0 CHECK (subtotal_amount_idr >= 0),
    discount_amount_idr INTEGER NOT NULL DEFAULT 0 CHECK (discount_amount_idr >= 0),
    voucher_redemption_id INTEGER,
    shipping_address TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
);
CREATE INDEX IF NOT EXISTS ix_orders_user_id ON orders(user_id);
CREATE INDEX IF NOT EXISTS ix_orders_order_number ON orders(order_number);
CREATE INDEX IF NOT EXISTS ix_orders_status ON orders(status);

CREATE TABLE IF NOT EXISTS seller_orders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id INTEGER NOT NULL REFERENCES orders(id) ON DELETE RESTRICT,
    store_id INTEGER NOT NULL REFERENCES stores(id) ON DELETE RESTRICT,
    status TEXT NOT NULL DEFAULT 'pending',
    total_amount_idr INTEGER NOT NULL CHECK (total_amount_idr >= 0),
    courier_name TEXT,
    tracking_number TEXT,
    shipped_at TEXT,
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
);
CREATE INDEX IF NOT EXISTS ix_seller_orders_order_id ON seller_orders(order_id);
CREATE INDEX IF NOT EXISTS ix_seller_orders_store_id ON seller_orders(store_id);

CREATE TABLE IF NOT EXISTS order_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id INTEGER NOT NULL REFERENCES orders(id) ON DELETE RESTRICT,
    seller_order_id INTEGER REFERENCES seller_orders(id) ON DELETE SET NULL,
    product_id INTEGER NOT NULL REFERENCES products(id) ON DELETE RESTRICT,
    store_id INTEGER NOT NULL REFERENCES stores(id) ON DELETE RESTRICT,
    product_name TEXT NOT NULL,
    unit_price_idr INTEGER NOT NULL CHECK (unit_price_idr >= 0),
    quantity INTEGER NOT NULL CHECK (quantity >= 1)
);
CREATE INDEX IF NOT EXISTS ix_order_items_order_id ON order_items(order_id);
CREATE INDEX IF NOT EXISTS ix_order_items_seller_order_id ON order_items(seller_order_id);
CREATE INDEX IF NOT EXISTS ix_order_items_product_id ON order_items(product_id);

CREATE TABLE IF NOT EXISTS product_reviews (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    product_id INTEGER NOT NULL REFERENCES products(id) ON DELETE RESTRICT,
    order_id INTEGER NOT NULL REFERENCES orders(id) ON DELETE RESTRICT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    rating INTEGER NOT NULL CHECK (rating BETWEEN 1 AND 5),
    title TEXT NOT NULL DEFAULT '',
    comment TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    UNIQUE(user_id, product_id)
);
CREATE INDEX IF NOT EXISTS ix_product_reviews_product_id ON product_reviews(product_id);
CREATE INDEX IF NOT EXISTS ix_product_reviews_order_id ON product_reviews(order_id);
CREATE INDEX IF NOT EXISTS ix_product_reviews_user_id ON product_reviews(user_id);

CREATE TABLE IF NOT EXISTS wishlist_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    product_id INTEGER NOT NULL REFERENCES products(id) ON DELETE CASCADE,
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    UNIQUE(user_id, product_id)
);
CREATE INDEX IF NOT EXISTS ix_wishlist_items_user_id ON wishlist_items(user_id);
CREATE INDEX IF NOT EXISTS ix_wishlist_items_product_id ON wishlist_items(product_id);

CREATE TABLE IF NOT EXISTS order_cancellations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id INTEGER NOT NULL UNIQUE REFERENCES orders(id) ON DELETE RESTRICT,
    restored_at TEXT,
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
);
CREATE INDEX IF NOT EXISTS ix_order_cancellations_order_id ON order_cancellations(order_id);

CREATE TABLE IF NOT EXISTS buyer_addresses (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    recipient_name TEXT NOT NULL,
    phone TEXT NOT NULL,
    label TEXT NOT NULL DEFAULT 'Rumah',
    province TEXT NOT NULL,
    city TEXT NOT NULL,
    district TEXT NOT NULL,
    postal_code TEXT NOT NULL,
    address_line TEXT NOT NULL,
    notes TEXT NOT NULL DEFAULT '',
    is_default INTEGER NOT NULL DEFAULT 0 CHECK (is_default IN (0, 1)),
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
);
CREATE INDEX IF NOT EXISTS ix_buyer_addresses_user_default ON buyer_addresses(user_id, is_default);

CREATE TABLE IF NOT EXISTS bank_transfer_submissions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id INTEGER NOT NULL UNIQUE REFERENCES orders(id) ON DELETE RESTRICT,
    buyer_user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    amount_idr INTEGER NOT NULL CHECK (amount_idr > 0),
    payer_name TEXT NOT NULL,
    transfer_reference TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending_review'
        CHECK (status IN ('pending_review', 'verified', 'rejected')),
    reviewed_by_user_id INTEGER REFERENCES users(id),
    review_note TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    reviewed_at TEXT
);
CREATE INDEX IF NOT EXISTS ix_bank_transfer_submissions_status ON bank_transfer_submissions(status);
CREATE INDEX IF NOT EXISTS ix_bank_transfer_submissions_buyer ON bank_transfer_submissions(buyer_user_id);

CREATE TABLE IF NOT EXISTS order_status_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id INTEGER NOT NULL REFERENCES orders(id) ON DELETE RESTRICT,
    from_status TEXT,
    to_status TEXT NOT NULL,
    changed_by_user_id INTEGER REFERENCES users(id),
    note TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
);
CREATE INDEX IF NOT EXISTS ix_order_status_history_order_id ON order_status_history(order_id);

CREATE TABLE IF NOT EXISTS affiliate_profiles (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL UNIQUE REFERENCES users(id) ON DELETE CASCADE,
    display_name TEXT NOT NULL,
    channel_url TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending_review'
        CHECK (status IN ('pending_review', 'approved', 'rejected')),
    commission_rate_bps INTEGER NOT NULL DEFAULT 500 CHECK (commission_rate_bps BETWEEN 0 AND 3000),
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
);
CREATE TABLE IF NOT EXISTS affiliate_product_links (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    affiliate_user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    product_id INTEGER NOT NULL REFERENCES products(id) ON DELETE RESTRICT,
    code TEXT NOT NULL UNIQUE,
    click_count INTEGER NOT NULL DEFAULT 0 CHECK (click_count >= 0),
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    UNIQUE(affiliate_user_id, product_id)
);
CREATE INDEX IF NOT EXISTS ix_affiliate_product_links_code ON affiliate_product_links(code);
CREATE TABLE IF NOT EXISTS affiliate_commissions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id INTEGER NOT NULL REFERENCES orders(id) ON DELETE RESTRICT,
    affiliate_user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    affiliate_link_id INTEGER NOT NULL REFERENCES affiliate_product_links(id) ON DELETE RESTRICT,
    product_id INTEGER NOT NULL REFERENCES products(id) ON DELETE RESTRICT,
    eligible_sales_idr INTEGER NOT NULL CHECK (eligible_sales_idr >= 0),
    commission_rate_bps INTEGER NOT NULL CHECK (commission_rate_bps BETWEEN 0 AND 3000),
    commission_amount_idr INTEGER NOT NULL CHECK (commission_amount_idr >= 0),
    status TEXT NOT NULL DEFAULT 'pending_payment',
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    UNIQUE(order_id, affiliate_link_id)
);
CREATE INDEX IF NOT EXISTS ix_affiliate_commissions_affiliate ON affiliate_commissions(affiliate_user_id);

CREATE TABLE IF NOT EXISTS buyer_point_ledger (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    points INTEGER NOT NULL CHECK (points <> 0),
    entry_type TEXT NOT NULL,
    source_type TEXT NOT NULL,
    source_id TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    UNIQUE(user_id, source_type, source_id, entry_type)
);
CREATE INDEX IF NOT EXISTS ix_buyer_point_ledger_user ON buyer_point_ledger(user_id);

CREATE TABLE IF NOT EXISTS buyer_missions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    mission_type TEXT NOT NULL,
    reward_points INTEGER NOT NULL CHECK (reward_points > 0),
    is_active INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0,1)),
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
);
CREATE TABLE IF NOT EXISTS buyer_game_campaigns (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    game_type TEXT NOT NULL,
    question TEXT NOT NULL DEFAULT '',
    answer TEXT NOT NULL DEFAULT '',
    prizes_json TEXT NOT NULL DEFAULT '[]',
    is_active INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0,1)),
    starts_at TEXT,
    ends_at TEXT,
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
);
CREATE INDEX IF NOT EXISTS ix_buyer_game_campaigns_type ON buyer_game_campaigns(game_type);
CREATE TABLE IF NOT EXISTS buyer_game_plays (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    game_type TEXT NOT NULL,
    play_date TEXT NOT NULL,
    points_awarded INTEGER NOT NULL DEFAULT 0,
    outcome TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    UNIQUE(user_id, game_type, play_date)
);
CREATE INDEX IF NOT EXISTS ix_buyer_game_plays_user ON buyer_game_plays(user_id);

CREATE TABLE IF NOT EXISTS support_tickets (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ticket_number TEXT NOT NULL UNIQUE,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    category TEXT NOT NULL,
    subject TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'open',
    priority TEXT NOT NULL DEFAULT 'normal',
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
);
CREATE INDEX IF NOT EXISTS ix_support_tickets_user ON support_tickets(user_id);
CREATE INDEX IF NOT EXISTS ix_support_tickets_status ON support_tickets(status);
CREATE TABLE IF NOT EXISTS support_messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ticket_id INTEGER NOT NULL REFERENCES support_tickets(id) ON DELETE CASCADE,
    sender_user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    message TEXT NOT NULL,
    is_internal INTEGER NOT NULL DEFAULT 0 CHECK (is_internal IN (0,1)),
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
);
CREATE INDEX IF NOT EXISTS ix_support_messages_ticket ON support_messages(ticket_id);

CREATE TABLE IF NOT EXISTS seller_wallet_accounts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL UNIQUE REFERENCES users(id) ON DELETE RESTRICT,
    available_balance_idr INTEGER NOT NULL DEFAULT 0 CHECK (available_balance_idr >= 0),
    pending_balance_idr INTEGER NOT NULL DEFAULT 0 CHECK (pending_balance_idr >= 0),
    reserved_balance_idr INTEGER NOT NULL DEFAULT 0 CHECK (reserved_balance_idr >= 0),
    recovery_due_balance_idr INTEGER NOT NULL DEFAULT 0 CHECK (recovery_due_balance_idr >= 0),
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
);
CREATE TABLE IF NOT EXISTS seller_wallet_ledger (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    wallet_account_id INTEGER NOT NULL REFERENCES seller_wallet_accounts(id) ON DELETE RESTRICT,
    seller_user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    entry_type TEXT NOT NULL,
    balance_bucket TEXT NOT NULL CHECK (balance_bucket IN ('available','pending','reserved')),
    amount_idr INTEGER NOT NULL CHECK (amount_idr <> 0),
    source_type TEXT NOT NULL,
    source_id TEXT NOT NULL,
    idempotency_key TEXT NOT NULL UNIQUE,
    description TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
);
CREATE INDEX IF NOT EXISTS ix_seller_wallet_ledger_user ON seller_wallet_ledger(seller_user_id);

CREATE TABLE IF NOT EXISTS seller_payout_bank_accounts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL UNIQUE REFERENCES users(id) ON DELETE RESTRICT,
    bank_code TEXT NOT NULL,
    bank_name TEXT NOT NULL,
    account_holder_name TEXT NOT NULL,
    account_number_encrypted TEXT NOT NULL,
    account_number_last4 TEXT NOT NULL,
    verification_status TEXT NOT NULL DEFAULT 'pending_review'
        CHECK (verification_status IN ('pending_review','verified','rejected')),
    verification_note TEXT,
    reviewed_by_user_id INTEGER REFERENCES users(id),
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    reviewed_at TEXT
);
CREATE TABLE IF NOT EXISTS seller_payout_requests (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    seller_user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    bank_account_id INTEGER NOT NULL REFERENCES seller_payout_bank_accounts(id) ON DELETE RESTRICT,
    amount_idr INTEGER NOT NULL CHECK (amount_idr >= 25000),
    status TEXT NOT NULL DEFAULT 'pending_review'
        CHECK (status IN ('pending_review','approved_pending_provider','rejected')),
    idempotency_key TEXT NOT NULL UNIQUE,
    seller_note TEXT,
    admin_note TEXT,
    reviewed_by_user_id INTEGER REFERENCES users(id),
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    reviewed_at TEXT
);
CREATE INDEX IF NOT EXISTS ix_seller_payout_requests_seller ON seller_payout_requests(seller_user_id);
CREATE TABLE IF NOT EXISTS marketplace_fee_policies (
    id INTEGER PRIMARY KEY,
    fee_rate_bps INTEGER NOT NULL DEFAULT 100 CHECK (fee_rate_bps BETWEEN 0 AND 1000),
    is_active INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0,1)),
    updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
);
INSERT OR IGNORE INTO marketplace_fee_policies(id, fee_rate_bps, is_active) VALUES (1, 100, 1);

CREATE TABLE IF NOT EXISTS marketplace_ledger_entries (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id INTEGER NOT NULL REFERENCES orders(id) ON DELETE RESTRICT,
    seller_order_id INTEGER NOT NULL UNIQUE REFERENCES seller_orders(id) ON DELETE RESTRICT,
    seller_user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    payment_method TEXT NOT NULL,
    gross_amount_idr INTEGER NOT NULL,
    marketplace_fee_idr INTEGER NOT NULL,
    seller_net_idr INTEGER NOT NULL,
    recovery_offset_idr INTEGER NOT NULL DEFAULT 0 CHECK (recovery_offset_idr >= 0),
    settlement_status TEXT NOT NULL DEFAULT 'held',
    idempotency_key TEXT NOT NULL UNIQUE,
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    released_at TEXT
);
CREATE INDEX IF NOT EXISTS ix_marketplace_ledger_order ON marketplace_ledger_entries(order_id);
