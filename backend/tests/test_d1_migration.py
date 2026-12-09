import sqlite3
from pathlib import Path

import pytest


MIGRATIONS = [
    Path(__file__).resolve().parents[1] / "d1_migrations" / "0001_auth_core.sql",
    Path(__file__).resolve().parents[1] / "d1_migrations" / "0002_marketplace_core.sql",
]


@pytest.fixture()
def d1_schema():
    connection = sqlite3.connect(":memory:")
    connection.execute("PRAGMA foreign_keys = ON")
    for migration in MIGRATIONS:
        connection.executescript(migration.read_text(encoding="utf-8"))
    yield connection
    connection.close()


def test_auth_core_tables_exist(d1_schema):
    names = {
        row[0]
        for row in d1_schema.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table'"
        ).fetchall()
    }
    assert {
        "users",
        "password_reset_tokens",
        "seller_applications",
        "seller_legal_profiles",
        "referral_codes",
        "referral_attributions",
    }.issubset(names)


def test_user_email_and_username_are_unique_case_insensitively(d1_schema):
    d1_schema.execute(
        "INSERT INTO users(email, username, full_name, password_hash) VALUES (?, ?, ?, ?)",
        ("buyer@example.test", "buyer_one", "Buyer One", "hash"),
    )
    with pytest.raises(sqlite3.IntegrityError):
        d1_schema.execute(
            "INSERT INTO users(email, username, full_name, password_hash) VALUES (?, ?, ?, ?)",
            ("BUYER@example.test", "buyer_two", "Buyer Two", "hash"),
        )
    with pytest.raises(sqlite3.IntegrityError):
        d1_schema.execute(
            "INSERT INTO users(email, username, full_name, password_hash) VALUES (?, ?, ?, ?)",
            ("other@example.test", "BUYER_ONE", "Buyer Two", "hash"),
        )


def test_seller_legal_profile_requires_valid_nib_length(d1_schema):
    cursor = d1_schema.execute(
        "INSERT INTO users(email, username, full_name, password_hash) VALUES (?, ?, ?, ?)",
        ("seller@example.test", "seller_one", "Seller One", "hash"),
    )
    user_id = cursor.lastrowid
    with pytest.raises(sqlite3.IntegrityError):
        d1_schema.execute(
            """INSERT INTO seller_legal_profiles
               (user_id, nib_number, business_entity_type, kbli_code, business_address)
               VALUES (?, ?, ?, ?, ?)""",
            (user_id, "123", "perorangan", "12345", "Alamat usaha yang valid"),
        )


def test_referral_attribution_prevents_self_referral(d1_schema):
    cursor = d1_schema.execute(
        "INSERT INTO users(email, username, full_name, password_hash) VALUES (?, ?, ?, ?)",
        ("same@example.test", "same_user", "Same User", "hash"),
    )
    user_id = cursor.lastrowid
    with pytest.raises(sqlite3.IntegrityError):
        d1_schema.execute(
            """INSERT INTO referral_attributions
               (referrer_user_id, referred_user_id, referral_code)
               VALUES (?, ?, ?)""",
            (user_id, user_id, "MAI1234567890"),
        )


def test_user_delete_cascades_auth_records(d1_schema):
    cursor = d1_schema.execute(
        "INSERT INTO users(email, username, full_name, password_hash) VALUES (?, ?, ?, ?)",
        ("buyer@example.test", "buyer_one", "Buyer One", "hash"),
    )
    user_id = cursor.lastrowid
    d1_schema.execute(
        "INSERT INTO password_reset_tokens(user_id, token_hash, expires_at) VALUES (?, ?, ?)",
        (user_id, "a" * 64, "2030-01-01T00:00:00Z"),
    )
    d1_schema.execute("DELETE FROM users WHERE id = ?", (user_id,))
    count = d1_schema.execute(
        "SELECT COUNT(*) FROM password_reset_tokens WHERE user_id = ?", (user_id,)
    ).fetchone()[0]
    assert count == 0


def test_marketplace_core_tables_exist(d1_schema):
    names = {
        row[0]
        for row in d1_schema.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table'"
        ).fetchall()
    }
    assert {
        "stores", "products", "cart_items", "orders", "seller_orders",
        "order_items", "product_reviews", "wishlist_items", "buyer_addresses", "order_cancellations", "order_status_history", "bank_transfer_submissions", "affiliate_profiles", "affiliate_product_links", "affiliate_commissions", "buyer_point_ledger", "buyer_missions", "buyer_game_campaigns", "buyer_game_plays", "support_tickets", "support_messages", "seller_wallet_accounts", "seller_wallet_ledger", "seller_payout_bank_accounts", "seller_payout_requests", "marketplace_fee_policies", "marketplace_ledger_entries",
    }.issubset(names)


def test_marketplace_foreign_keys_and_constraints(d1_schema):
    user = d1_schema.execute(
        "INSERT INTO users(email, username, full_name, password_hash) VALUES (?, ?, ?, ?)",
        ("seller@example.test", "seller_one", "Seller One", "hash"),
    )
    user_id = user.lastrowid
    store = d1_schema.execute(
        "INSERT INTO stores(owner_user_id, name, slug) VALUES (?, ?, ?)",
        (user_id, "Toko Seller", "toko-seller"),
    )
    store_id = store.lastrowid
    product = d1_schema.execute(
        """INSERT INTO products(store_id, name, slug, price_idr, stock_quantity, status)
           VALUES (?, ?, ?, ?, ?, 'active')""",
        (store_id, "Produk Uji", "produk-uji", 25000, 4),
    )
    product_id = product.lastrowid
    with pytest.raises(sqlite3.IntegrityError):
        d1_schema.execute(
            "INSERT INTO cart_items(user_id, product_id, quantity) VALUES (?, ?, ?)",
            (user_id, product_id, 101),
        )
    with pytest.raises(sqlite3.IntegrityError):
        d1_schema.execute(
            "INSERT INTO products(store_id, name, slug, price_idr) VALUES (?, ?, ?, ?)",
            (store_id, "Produk Invalid", "produk-invalid", -1),
        )


def test_review_rating_and_wishlist_uniqueness(d1_schema):
    user_id = d1_schema.execute(
        "INSERT INTO users(email, username, full_name, password_hash) VALUES (?, ?, ?, ?)",
        ("buyer@example.test", "buyer_one", "Buyer One", "hash"),
    ).lastrowid
    store_id = d1_schema.execute(
        "INSERT INTO stores(owner_user_id, name, slug) VALUES (?, ?, ?)",
        (user_id, "Toko Buyer", "toko-buyer"),
    ).lastrowid
    product_id = d1_schema.execute(
        "INSERT INTO products(store_id, name, slug, price_idr) VALUES (?, ?, ?, ?)",
        (store_id, "Produk", "produk", 10000),
    ).lastrowid
    order_id = d1_schema.execute(
        """INSERT INTO orders(user_id, order_number, total_amount_idr, shipping_address)
           VALUES (?, ?, ?, ?)""",
        (user_id, "RAMEIN-ORDER-001", 10000, "Alamat pembeli lengkap Bandung"),
    ).lastrowid
    d1_schema.execute(
        "INSERT INTO wishlist_items(user_id, product_id) VALUES (?, ?)",
        (user_id, product_id),
    )
    with pytest.raises(sqlite3.IntegrityError):
        d1_schema.execute(
            "INSERT INTO wishlist_items(user_id, product_id) VALUES (?, ?)",
            (user_id, product_id),
        )
    with pytest.raises(sqlite3.IntegrityError):
        d1_schema.execute(
            """INSERT INTO product_reviews(product_id, order_id, user_id, rating)
               VALUES (?, ?, ?, ?)""",
            (product_id, order_id, user_id, 6),
        )


def test_marketplace_settlement_tracks_recovery_offsets(d1_schema):
    columns = {
        row[1] for row in d1_schema.execute("PRAGMA table_info(marketplace_ledger_entries)").fetchall()
    }
    assert "recovery_offset_idr" in columns
