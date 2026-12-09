import asyncio
import sqlite3
from pathlib import Path

import pytest
from fastapi import HTTPException

from app.d1 import D1Execution
from app.api import d1_auth, d1_sellers_catalog, d1_cart, d1_reviews, d1_orders, d1_addresses
from app.schemas import CartItemCreate, CartItemUpdate, CheckoutRequest, LoginRequest, ProductCreate, ProductStatusUpdate, ProductUpdate, ProductReviewCreate, RegisterRequest, StoreCreate
from app.address_schemas import BuyerAddressCreate, BuyerAddressUpdate


class SQLiteD1:
    """SQLite-backed D1 test double that executes the real migration and SQL."""

    def __init__(self):
        self.connection = sqlite3.connect(":memory:")
        self.connection.row_factory = sqlite3.Row
        migrations = Path(__file__).parents[1] / "d1_migrations"
        for name in ("0001_auth_core.sql", "0002_marketplace_core.sql"):
            self.connection.executescript((migrations / name).read_text(encoding="utf-8"))

    async def first(self, sql, params=(), column=None):
        row = self.connection.execute(sql, tuple(params)).fetchone()
        if row is None:
            return None
        result = dict(row)
        return result.get(column) if column else result

    async def all(self, sql, params=()):
        return [dict(row) for row in self.connection.execute(sql, tuple(params)).fetchall()]

    async def run(self, sql, params=()):
        cursor = self.connection.execute(sql, tuple(params))
        self.connection.commit()
        return D1Execution(success=True, results=[], meta={"changes": cursor.rowcount})

    async def batch(self, statements):
        results = []
        try:
            self.connection.execute("BEGIN")
            for sql, params in statements:
                cursor = self.connection.execute(sql, tuple(params))
                results.append(D1Execution(
                    success=True,
                    results=[],
                    meta={"changes": cursor.rowcount, "last_row_id": cursor.lastrowid},
                ))
            self.connection.commit()
            return results
        except Exception:
            self.connection.rollback()
            raise


@pytest.fixture
def d1(monkeypatch):
    db = SQLiteD1()
    monkeypatch.setattr(d1_auth, "hash_password", lambda value: f"hashed:{value}")
    monkeypatch.setattr(d1_auth, "verify_password", lambda value, hashed: hashed == f"hashed:{value}")
    monkeypatch.setattr(d1_auth, "create_access_token", lambda subject: f"token:{subject}")
    monkeypatch.setattr(d1_auth, "decode_access_token", lambda token: token.removeprefix("token:"))
    return db


def test_d1_register_buyer_and_login(d1):
    payload = RegisterRequest(
        email="buyer@example.com",
        full_name="Buyer Test",
        password="correct-horse-battery",
        username="buyer_test",
    )
    registered = asyncio.run(d1_auth.register(payload, d1))
    assert registered.user.email == "buyer@example.com"
    assert registered.user.username == "buyer_test"
    assert registered.access_token == f"token:{registered.user.id}"

    logged_in = asyncio.run(d1_auth.login(
        LoginRequest(username="buyer_test", password="correct-horse-battery"), d1
    ))
    assert logged_in.user.id == registered.user.id


def test_d1_register_seller_creates_application_and_legal_profile(d1):
    payload = RegisterRequest(
        email="seller@example.com",
        full_name="Seller Test",
        phone="+628123456789",
        password="correct-horse-battery",
        account_type="seller",
        business_name="Usaha Seller",
        store_name="Toko Seller",
        product_categories=["Fashion", "Aksesoris"],
        nib_number="1234567890123",
        business_entity_type="perorangan",
        kbli_code="47711",
        business_address="Jalan Contoh Nomor 123, Bandung",
    )
    result = asyncio.run(d1_auth.register(payload, d1))
    user_id = result.user.id
    application = asyncio.run(d1.first(
        "SELECT business_name, product_categories FROM seller_applications WHERE user_id = ?",
        (user_id,),
    ))
    legal = asyncio.run(d1.first(
        "SELECT nib_number, legal_status FROM seller_legal_profiles WHERE user_id = ?",
        (user_id,),
    ))
    assert application == {
        "business_name": "Usaha Seller",
        "product_categories": "Fashion, Aksesoris",
    }
    assert legal["nib_number"] == "1234567890123"
    assert legal["legal_status"] == "pending_review"


def test_d1_registration_is_atomic_when_username_conflicts(d1):
    first = RegisterRequest(
        email="first@example.com", username="same_name",
        full_name="First User", password="correct-horse-battery",
    )
    asyncio.run(d1_auth.register(first, d1))
    second = RegisterRequest(
        email="second@example.com", username="same_name",
        full_name="Second User", password="correct-horse-battery",
    )
    with pytest.raises(HTTPException) as error:
        asyncio.run(d1_auth.register(second, d1))
    assert error.value.status_code == 409
    assert asyncio.run(d1.first(
        "SELECT id FROM users WHERE email = ?", ("second@example.com",)
    )) is None


def test_d1_referral_attribution_is_created_atomically(d1):
    referrer = RegisterRequest(
        email="referrer@example.com", full_name="Referrer",
        password="correct-horse-battery",
    )
    referrer_result = asyncio.run(d1_auth.register(referrer, d1))
    code = asyncio.run(d1.first(
        "SELECT code FROM referral_codes WHERE user_id = ?", (referrer_result.user.id,)
    ))["code"]
    referred = RegisterRequest(
        email="referred@example.com", full_name="Referred",
        password="correct-horse-battery", referral_code=code,
    )
    result = asyncio.run(d1_auth.register(referred, d1))
    attribution = asyncio.run(d1.first(
        "SELECT referrer_user_id, referred_user_id, referral_code FROM referral_attributions WHERE referred_user_id = ?",
        (result.user.id,),
    ))
    assert attribution["referrer_user_id"] == referrer_result.user.id
    assert attribution["referred_user_id"] == result.user.id
    assert attribution["referral_code"] == code


def test_d1_password_recovery_is_single_use(d1, monkeypatch):
    monkeypatch.setattr(d1_auth.settings, "app_env", "development")
    payload = RegisterRequest(
        email="recover@example.com", full_name="Recover User",
        password="original-password",
    )
    asyncio.run(d1_auth.register(payload, d1))
    recovery = asyncio.run(d1_auth.forgot_password(
        d1_auth.ForgotPasswordRequest(email="recover@example.com"), d1
    ))
    assert recovery.development_token

    reset = d1_auth.ResetPasswordRequest(
        token=recovery.development_token,
        new_password="replacement-password",
    )
    result = asyncio.run(d1_auth.reset_password(reset, d1))
    assert "berhasil diperbarui" in result["message"]
    logged_in = asyncio.run(d1_auth.login(
        LoginRequest(username="recover", password="replacement-password"), d1
    ))
    assert logged_in.user.email == "recover@example.com"

    with pytest.raises(HTTPException) as error:
        asyncio.run(d1_auth.reset_password(reset, d1))
    assert error.value.status_code == 400


def test_d1_seller_store_and_product_lifecycle(d1):
    registration = RegisterRequest(
        email="seller-flow@example.com", full_name="Seller Flow",
        password="correct-horse-battery", account_type="seller",
        business_name="Seller Flow Business", store_name="Seller Flow Store",
        product_categories=["Fashion"], nib_number="1234567890123",
        business_entity_type="perorangan", kbli_code="47711",
        business_address="Jalan Contoh Nomor 123, Bandung",
    )
    result = asyncio.run(d1_auth.register(registration, d1))
    user_id = result.user.id
    d1.connection.execute("UPDATE users SET role='seller' WHERE id=?", (user_id,))
    d1.connection.execute(
        "UPDATE seller_applications SET status='approved' WHERE user_id=?", (user_id,)
    )
    d1.connection.commit()
    user = {"id": user_id, "role": "seller"}

    store = asyncio.run(d1_sellers_catalog.create_store(
        StoreCreate(name="Toko Seller", slug="toko-seller", description="Toko uji"),
        user, d1,
    ))
    assert store.slug == "toko-seller"

    product = asyncio.run(d1_sellers_catalog.create_seller_product(
        ProductCreate(
            name="Produk Uji", slug="produk-uji", price_idr=25000,
            stock_quantity=3, category_name="Fashion",
        ),
        user, d1,
    ))
    assert product.status == "draft"
    assert asyncio.run(d1_sellers_catalog.list_public_products(q=None, category=None, offset=0, limit=20, db=d1)) == []

    published = asyncio.run(d1_sellers_catalog.update_seller_product_status(
        product.id, ProductStatusUpdate(status="active"), user, d1,
    ))
    assert published.status == "active"
    public_product = asyncio.run(d1_sellers_catalog.get_public_product("produk-uji", d1))
    assert public_product.id == product.id

    updated = asyncio.run(d1_sellers_catalog.update_seller_product(
        product.id, ProductUpdate(stock_quantity=0), user, d1,
    ))
    assert updated.stock_quantity == 0
    assert updated.status == "draft"


def test_d1_cart_and_wishlist_lifecycle(d1):
    buyer_id = d1.connection.execute(
        "INSERT INTO users(email, username, full_name, password_hash) VALUES (?, ?, ?, ?)",
        ("buyer-cart@example.com", "buyer_cart", "Buyer Cart", "hash"),
    ).lastrowid
    seller_id = d1.connection.execute(
        "INSERT INTO users(email, username, full_name, password_hash) VALUES (?, ?, ?, ?)",
        ("seller-cart@example.com", "seller_cart", "Seller Cart", "hash"),
    ).lastrowid
    store_id = d1.connection.execute(
        "INSERT INTO stores(owner_user_id, name, slug) VALUES (?, ?, ?)",
        (seller_id, "Toko Cart", "toko-cart"),
    ).lastrowid
    product_id = d1.connection.execute(
        """INSERT INTO products(store_id, name, slug, price_idr, stock_quantity, status)
           VALUES (?, ?, ?, ?, ?, 'active')""",
        (store_id, "Produk Cart", "produk-cart", 15000, 10),
    ).lastrowid
    d1.connection.commit()
    buyer = {"id": buyer_id, "role": "buyer"}

    cart = asyncio.run(d1_cart.add_cart_item(
        CartItemCreate(product_id=product_id, quantity=2), buyer, d1
    ))
    assert cart.total_quantity == 2
    assert cart.total_amount_idr == 30000

    cart = asyncio.run(d1_cart.update_cart_item(
        product_id, CartItemUpdate(quantity=4), buyer, d1
    ))
    assert cart.total_quantity == 4
    with pytest.raises(HTTPException) as error:
        asyncio.run(d1_cart.update_cart_item(
            product_id, CartItemUpdate(quantity=11), buyer, d1
        ))
    assert error.value.status_code == 409

    saved = asyncio.run(d1_cart.add_to_wishlist(product_id, buyer, d1))
    assert saved.product_id == product_id
    with pytest.raises(HTTPException) as duplicate:
        asyncio.run(d1_cart.add_to_wishlist(product_id, buyer, d1))
    assert duplicate.value.status_code == 409

    asyncio.run(d1_cart.remove_from_wishlist(product_id, buyer, d1))
    asyncio.run(d1_cart.remove_cart_item(product_id, buyer, d1))
    assert asyncio.run(d1_cart.get_cart(buyer, d1)).total_quantity == 0


def test_d1_review_requires_completed_purchase_and_is_unique(d1):
    buyer_id = d1.connection.execute(
        "INSERT INTO users(email, username, full_name, password_hash) VALUES (?, ?, ?, ?)",
        ("review-buyer@example.com", "review_buyer", "Review Buyer", "hash"),
    ).lastrowid
    seller_id = d1.connection.execute(
        "INSERT INTO users(email, username, full_name, password_hash) VALUES (?, ?, ?, ?)",
        ("review-seller@example.com", "review_seller", "Review Seller", "hash"),
    ).lastrowid
    store_id = d1.connection.execute(
        "INSERT INTO stores(owner_user_id, name, slug) VALUES (?, ?, ?)",
        (seller_id, "Toko Review", "toko-review"),
    ).lastrowid
    product_id = d1.connection.execute(
        """INSERT INTO products(store_id, name, slug, price_idr, stock_quantity, status)
           VALUES (?, ?, ?, ?, ?, 'active')""",
        (store_id, "Produk Review", "produk-review", 20000, 5),
    ).lastrowid
    order_id = d1.connection.execute(
        """INSERT INTO orders(user_id, order_number, total_amount_idr, shipping_address)
           VALUES (?, ?, ?, ?)""",
        (buyer_id, "MAI-REVIEW-ORDER", 20000, "Alamat lengkap pembeli, Bandung"),
    ).lastrowid
    seller_order_id = d1.connection.execute(
        "INSERT INTO seller_orders(order_id, store_id, status, total_amount_idr) VALUES (?, ?, 'completed', ?)",
        (order_id, store_id, 20000),
    ).lastrowid
    d1.connection.execute(
        """INSERT INTO order_items
           (order_id, seller_order_id, product_id, store_id, product_name, unit_price_idr, quantity)
           VALUES (?, ?, ?, ?, ?, ?, ?)""",
        (order_id, seller_order_id, product_id, store_id, "Produk Review", 20000, 1),
    )
    d1.connection.commit()

    payload = ProductReviewCreate(
        order_number="MAI-REVIEW-ORDER", rating=5,
        title="Bagus", comment="Produk sesuai deskripsi",
    )
    review = asyncio.run(d1_reviews.create_product_review(
        product_id, payload, {"id": buyer_id}, d1
    ))
    assert review.rating == 5
    listed = asyncio.run(d1_reviews.list_product_reviews(
        product_id, offset=0, limit=20, db=d1
    ))
    assert len(listed) == 1
    with pytest.raises(HTTPException) as duplicate:
        asyncio.run(d1_reviews.create_product_review(
            product_id, payload, {"id": buyer_id}, d1
        ))
    assert duplicate.value.status_code == 409


def test_d1_checkout_and_cancel_restores_stock_once(d1):
    buyer_id = d1.connection.execute(
        "INSERT INTO users(email, username, full_name, password_hash) VALUES (?, ?, ?, ?)",
        ("checkout-buyer@example.com", "checkout_buyer", "Checkout Buyer", "hash"),
    ).lastrowid
    seller_id = d1.connection.execute(
        "INSERT INTO users(email, username, full_name, password_hash) VALUES (?, ?, ?, ?)",
        ("checkout-seller@example.com", "checkout_seller", "Checkout Seller", "hash"),
    ).lastrowid
    store_id = d1.connection.execute(
        "INSERT INTO stores(owner_user_id, name, slug) VALUES (?, ?, ?)",
        (seller_id, "Toko Checkout", "toko-checkout"),
    ).lastrowid
    product_id = d1.connection.execute(
        """INSERT INTO products(store_id, name, slug, price_idr, stock_quantity, status)
           VALUES (?, ?, ?, ?, ?, 'active')""",
        (store_id, "Produk Checkout", "produk-checkout", 30000, 8),
    ).lastrowid
    d1.connection.execute(
        "INSERT INTO cart_items(user_id, product_id, quantity) VALUES (?, ?, ?)",
        (buyer_id, product_id, 3),
    )
    d1.connection.commit()
    buyer = {"id": buyer_id, "role": "buyer"}
    payload = CheckoutRequest(
        shipping_address="Jalan Uji Lengkap Nomor 10, Bandung",
        payment_method="bank_transfer",
    )
    order = asyncio.run(d1_orders.checkout(payload, buyer, d1))
    assert order.total_amount_idr == 90000
    assert order.status == "pending"
    assert len(order.items) == 1
    assert d1.connection.execute(
        "SELECT stock_quantity FROM products WHERE id=?", (product_id,)
    ).fetchone()[0] == 5
    assert d1.connection.execute(
        "SELECT COUNT(*) FROM cart_items WHERE user_id=?", (buyer_id,)
    ).fetchone()[0] == 0

    cancelled = asyncio.run(d1_orders.cancel_my_order(order.order_number, buyer, d1))
    assert cancelled.status == "cancelled"
    assert d1.connection.execute(
        "SELECT stock_quantity FROM products WHERE id=?", (product_id,)
    ).fetchone()[0] == 8
    with pytest.raises(HTTPException) as repeated:
        asyncio.run(d1_orders.cancel_my_order(order.order_number, buyer, d1))
    assert repeated.value.status_code == 409
    assert d1.connection.execute(
        "SELECT stock_quantity FROM products WHERE id=?", (product_id,)
    ).fetchone()[0] == 8


def test_d1_checkout_rejects_insufficient_stock_without_partial_order(d1):
    buyer_id = d1.connection.execute(
        "INSERT INTO users(email, username, full_name, password_hash) VALUES (?, ?, ?, ?)",
        ("low-stock-buyer@example.com", "low_stock_buyer", "Low Stock Buyer", "hash"),
    ).lastrowid
    seller_id = d1.connection.execute(
        "INSERT INTO users(email, username, full_name, password_hash) VALUES (?, ?, ?, ?)",
        ("low-stock-seller@example.com", "low_stock_seller", "Low Stock Seller", "hash"),
    ).lastrowid
    store_id = d1.connection.execute(
        "INSERT INTO stores(owner_user_id, name, slug) VALUES (?, ?, ?)",
        (seller_id, "Toko Stok", "toko-stok"),
    ).lastrowid
    product_id = d1.connection.execute(
        """INSERT INTO products(store_id, name, slug, price_idr, stock_quantity, status)
           VALUES (?, ?, ?, ?, ?, 'active')""",
        (store_id, "Stok Terbatas", "stok-terbatas", 10000, 1),
    ).lastrowid
    d1.connection.execute(
        "INSERT INTO cart_items(user_id, product_id, quantity) VALUES (?, ?, ?)",
        (buyer_id, product_id, 2),
    )
    d1.connection.commit()
    with pytest.raises(HTTPException) as error:
        asyncio.run(d1_orders.checkout(
            CheckoutRequest(shipping_address="Alamat lengkap pembeli di Bandung"),
            {"id": buyer_id, "role": "buyer"}, d1,
        ))
    assert error.value.status_code == 409
    assert d1.connection.execute("SELECT COUNT(*) FROM orders").fetchone()[0] == 0
    assert d1.connection.execute(
        "SELECT stock_quantity FROM products WHERE id=?", (product_id,)
    ).fetchone()[0] == 1


def test_d1_saved_address_default_and_checkout(d1):
    buyer_id = d1.connection.execute(
        "INSERT INTO users(email, username, full_name, password_hash) VALUES (?, ?, ?, ?)",
        ("address-buyer@example.com", "address_buyer", "Address Buyer", "hash"),
    ).lastrowid
    d1.connection.commit()
    buyer = {"id": buyer_id, "role": "buyer"}
    first = BuyerAddressCreate(
        recipient_name="Pembeli Uji", phone="+628123456789",
        province="Jawa Barat", city="Bandung", district="Coblong",
        postal_code="40132", address_line="Jalan Contoh Nomor 1",
    )
    address = asyncio.run(d1_addresses.create_address(first, buyer, d1))
    assert address.is_default is True

    updated_payload = BuyerAddressUpdate(
        recipient_name="Pembeli Uji", phone="+628123456789", label="Rumah",
        province="Jawa Barat", city="Bandung", district="Coblong",
        postal_code="40132", address_line="Jalan Contoh Nomor 2",
        notes="Pagar hitam", is_default=False,
    )
    updated = asyncio.run(d1_addresses.update_address(address.id, updated_payload, buyer, d1))
    assert updated.is_default is True
    listed = asyncio.run(d1_addresses.list_addresses(buyer, d1))
    assert len(listed) == 1

    seller_id = d1.connection.execute(
        "INSERT INTO users(email, username, full_name, password_hash) VALUES (?, ?, ?, ?)",
        ("address-seller@example.com", "address_seller", "Address Seller", "hash"),
    ).lastrowid
    store_id = d1.connection.execute(
        "INSERT INTO stores(owner_user_id, name, slug) VALUES (?, ?, ?)",
        (seller_id, "Toko Address", "toko-address"),
    ).lastrowid
    product_id = d1.connection.execute(
        """INSERT INTO products(store_id, name, slug, price_idr, stock_quantity, status)
           VALUES (?, ?, ?, ?, ?, 'active')""",
        (store_id, "Produk Address", "produk-address", 12000, 4),
    ).lastrowid
    d1.connection.execute(
        "INSERT INTO cart_items(user_id, product_id, quantity) VALUES (?, ?, 1)",
        (buyer_id, product_id),
    )
    d1.connection.commit()
    order = asyncio.run(d1_orders.checkout(
        CheckoutRequest(address_id=address.id),
        buyer, d1,
    ))
    assert "Jalan Contoh Nomor 2" in order.shipping_address
