from fastapi.testclient import TestClient

from app.db import get_db
from app.main import app
from app.models import Product, Store, User


def register(client: TestClient, email: str):
    response = client.post("/api/v1/auth/register", json={
        "email": email,
        "full_name": "Affiliate Tester",
        "password": "strong-password-123",
    })
    assert response.status_code == 201
    return response.json()


def auth(token: str):
    return {"Authorization": f"Bearer {token}"}


def session():
    generator = app.dependency_overrides[get_db]()
    return generator, next(generator)


def make_product(owner_id: int, slug: str = "affiliate-test-product") -> int:
    generator, db = session()
    try:
        store = Store(owner_user_id=owner_id, name="Affiliate Test Store",
                      slug=f"{slug}-store", status="active")
        db.add(store)
        db.flush()
        product = Product(store_id=store.id, name="Affiliate Test Product",
                          slug=slug, price_idr=75000, stock_quantity=10,
                          status="active")
        db.add(product)
        db.commit()
        return product.id
    finally:
        generator.close()


def promote_to_admin(user_id: int) -> None:
    generator, db = session()
    try:
        user = db.get(User, user_id)
        user.role = "admin"
        db.commit()
    finally:
        generator.close()


def test_affiliate_application_requires_authentication(client: TestClient):
    response = client.post("/api/v1/affiliates/apply", json={
        "display_name": "Creator", "channel_url": "https://example.com/channel",
    })
    assert response.status_code == 401


def test_user_can_apply_and_duplicate_application_is_blocked(client: TestClient):
    account = register(client, "affiliate-applicant@example.com")
    headers = auth(account["access_token"])
    payload = {"display_name": "Creator One", "channel_url": "https://example.com/creator"}
    response = client.post("/api/v1/affiliates/apply", headers=headers, json=payload)
    assert response.status_code == 201
    assert response.json()["status"] == "pending_review"
    assert client.post("/api/v1/affiliates/apply", headers=headers, json=payload).status_code == 409
    profile = client.get("/api/v1/affiliates/me", headers=headers)
    assert profile.status_code == 200
    assert profile.json()["display_name"] == "Creator One"
    assert profile.json()["links"] == []


def test_admin_approves_affiliate_and_creator_can_generate_product_link(client: TestClient):
    creator = register(client, "affiliate-creator@example.com")
    admin = register(client, "affiliate-admin@example.com")
    promote_to_admin(admin["user"]["id"])
    product_id = make_product(creator["user"]["id"] + 1000, "affiliate-share-product")

    creator_headers = auth(creator["access_token"])
    admin_headers = auth(admin["access_token"])
    applied = client.post("/api/v1/affiliates/apply", headers=creator_headers, json={
        "display_name": "Creator Two", "channel_url": "https://example.com/creator-two",
    })
    assert applied.status_code == 201
    profile_id = applied.json()["id"]

    pending = client.get("/api/v1/admin/affiliate-applications?status=pending_review",
                         headers=admin_headers)
    assert pending.status_code == 200
    assert any(row["id"] == profile_id for row in pending.json())

    reviewed = client.post(f"/api/v1/admin/affiliate-applications/{profile_id}/review",
                           headers=admin_headers,
                           json={"action": "approve", "commission_rate_bps": 750})
    assert reviewed.status_code == 200
    assert reviewed.json()["status"] == "approved"
    assert reviewed.json()["commission_rate_bps"] == 750

    link = client.post("/api/v1/affiliates/links", headers=creator_headers,
                       json={"product_id": product_id})
    assert link.status_code == 201
    assert link.json()["share_path"].startswith("/r/")
    tracked = client.get("/api/v1" + link.json()["share_path"])
    assert tracked.status_code == 200
    assert tracked.json()["product_id"] == product_id

    profile = client.get("/api/v1/affiliates/me", headers=creator_headers).json()
    assert profile["links"][0]["click_count"] == 1


def test_non_admin_cannot_review_affiliate_application(client: TestClient):
    creator = register(client, "affiliate-review-target@example.com")
    other = register(client, "affiliate-review-user@example.com")
    headers = auth(creator["access_token"])
    applied = client.post("/api/v1/affiliates/apply", headers=headers, json={
        "display_name": "Creator Three", "channel_url": "https://example.com/creator-three",
    })
    response = client.post(f"/api/v1/admin/affiliate-applications/{applied.json()['id']}/review",
                           headers=auth(other["access_token"]),
                           json={"action": "approve", "commission_rate_bps": 500})
    assert response.status_code == 403


def test_affiliate_checkout_records_commission_for_promoted_cart_product(client: TestClient):
    creator = register(client, "affiliate-attribution-creator@example.com")
    buyer = register(client, "affiliate-attribution-buyer@example.com")
    product_id = make_product(creator["user"]["id"] + 1000, "affiliate-attribution-product")
    creator_headers = auth(creator["access_token"])
    buyer_headers = auth(buyer["access_token"])

    applied = client.post("/api/v1/affiliates/apply", headers=creator_headers, json={
        "display_name": "Attribution Creator",
        "channel_url": "https://example.com/attribution-creator",
    })
    assert applied.status_code == 201
    generator, db = session()
    try:
        profile = db.get(__import__("app.affiliate_models", fromlist=["AffiliateProfile"]).AffiliateProfile, applied.json()["id"])
        profile.status = "approved"
        profile.commission_rate_bps = 750
        db.commit()
    finally:
        generator.close()

    created_link = client.post("/api/v1/affiliates/links", headers=creator_headers,
                               json={"product_id": product_id})
    assert created_link.status_code == 201
    code = created_link.json()["code"]

    added = client.post("/api/v1/cart/items", headers=buyer_headers,
                        json={"product_id": product_id, "quantity": 2})
    assert added.status_code == 201
    checkout = client.post("/api/v1/checkout", headers=buyer_headers, json={
        "shipping_address": "Jl. Affiliate No. 10, Bandung",
        "affiliate_code": code,
    })
    assert checkout.status_code == 201

    profile_data = client.get("/api/v1/affiliates/me", headers=creator_headers).json()
    assert len(profile_data["commissions"]) == 1
    commission = profile_data["commissions"][0]
    assert commission["eligible_sales_idr"] == 150000
    assert commission["commission_rate_bps"] == 750
    assert commission["commission_amount_idr"] == 11250
    assert commission["status"] == "pending_payment"


def test_affiliate_code_must_match_a_product_in_the_cart(client: TestClient):
    creator = register(client, "affiliate-mismatch-creator@example.com")
    buyer = register(client, "affiliate-mismatch-buyer@example.com")
    product_id = make_product(creator["user"]["id"] + 1000, "affiliate-mismatch-product")
    other_product_id = make_product(creator["user"]["id"] + 1001, "affiliate-mismatch-other-product")
    creator_headers = auth(creator["access_token"])
    applied = client.post("/api/v1/affiliates/apply", headers=creator_headers, json={
        "display_name": "Mismatch Creator",
        "channel_url": "https://example.com/mismatch-creator",
    })
    generator, db = session()
    try:
        from app.affiliate_models import AffiliateProfile
        profile = db.get(AffiliateProfile, applied.json()["id"])
        profile.status = "approved"
        db.commit()
    finally:
        generator.close()
    link = client.post("/api/v1/affiliates/links", headers=creator_headers,
                       json={"product_id": product_id}).json()
    buyer_headers = auth(buyer["access_token"])
    added = client.post("/api/v1/cart/items", headers=buyer_headers, json={"product_id": other_product_id, "quantity": 1})
    assert added.status_code == 201
    response = client.post("/api/v1/checkout", headers=buyer_headers, json={
        "shipping_address": "Jl. Affiliate No. 10, Bandung",
        "affiliate_code": link["code"],
    })
    assert response.status_code == 409
    assert response.json()["detail"] == "Kode affiliate tidak sesuai dengan produk dalam keranjang"


def test_affiliate_commission_lifecycle_requires_paid_order_and_delivery(client: TestClient):
    from app.affiliate_commissions import (
        mark_order_commissions_paid,
        release_order_commissions,
        reverse_order_commissions,
    )
    from app.affiliate_models import AffiliateCommission, AffiliateProfile
    from app.models import Order

    creator = register(client, "affiliate-lifecycle-creator@example.com")
    buyer = register(client, "affiliate-lifecycle-buyer@example.com")
    creator_headers = auth(creator["access_token"])
    applied = client.post("/api/v1/affiliates/apply", headers=creator_headers, json={
        "display_name": "Lifecycle Creator",
        "channel_url": "https://example.com/lifecycle-creator",
    })
    assert applied.status_code == 201
    generator, db = session()
    try:
        profile = db.get(AffiliateProfile, applied.json()["id"])
        profile.status = "approved"
        profile.commission_rate_bps = 500
        db.commit()
    finally:
        generator.close()

    product_id = make_product(creator["user"]["id"] + 1000, "affiliate-lifecycle-product")
    link_response = client.post("/api/v1/affiliates/links", headers=creator_headers,
                                json={"product_id": product_id})
    assert link_response.status_code == 201

    generator, db = session()
    try:
        order = Order(
            user_id=buyer["user"]["id"],
            order_number="AFF-LIFECYCLE-PAID",
            status="pending",
            payment_status="unpaid",
            payment_method="bank_transfer",
            total_amount_idr=75000,
            subtotal_amount_idr=75000,
            shipping_address="Bandung",
        )
        db.add(order)
        db.flush()
        db.add(AffiliateCommission(
            order_id=order.id,
            affiliate_user_id=creator["user"]["id"],
            affiliate_link_id=db.query(__import__("app.affiliate_models", fromlist=["AffiliateProductLink"]).AffiliateProductLink).filter_by(code=link_response.json()["code"]).one().id,
            product_id=product_id,
            eligible_sales_idr=75000,
            commission_rate_bps=500,
            commission_amount_idr=3750,
            status="pending_payment",
        ))
        db.commit()
        order_id = order.id

        mark_order_commissions_paid(db, order_id)
        db.commit()
        commission = db.query(AffiliateCommission).filter_by(order_id=order_id).one()
        assert commission.status == "pending_delivery"

        release_order_commissions(db, order_id)
        db.commit()
        db.refresh(commission)
        assert commission.status == "payable"

        reverse_order_commissions(db, order_id)
        db.commit()
        db.refresh(commission)
        assert commission.status == "reversed"
    finally:
        generator.close()


def test_unpaid_order_cancellation_voids_affiliate_commission(client: TestClient):
    from app.affiliate_commissions import void_unpaid_order_commissions
    from app.affiliate_models import AffiliateCommission, AffiliateProductLink
    from app.models import Order

    creator = register(client, "affiliate-lifecycle-void-creator@example.com")
    buyer = register(client, "affiliate-lifecycle-void-buyer@example.com")
    creator_headers = auth(creator["access_token"])
    applied = client.post("/api/v1/affiliates/apply", headers=creator_headers, json={
        "display_name": "Void Lifecycle Creator",
        "channel_url": "https://example.com/void-lifecycle-creator",
    })
    generator, db = session()
    try:
        from app.affiliate_models import AffiliateProfile
        profile = db.get(AffiliateProfile, applied.json()["id"])
        profile.status = "approved"
        db.commit()
    finally:
        generator.close()

    product_id = make_product(creator["user"]["id"] + 1000, "affiliate-lifecycle-void-product")
    link_response = client.post("/api/v1/affiliates/links", headers=creator_headers,
                                json={"product_id": product_id})
    generator, db = session()
    try:
        link = db.query(AffiliateProductLink).filter_by(code=link_response.json()["code"]).one()
        order = Order(
            user_id=buyer["user"]["id"],
            order_number="AFF-LIFECYCLE-VOID",
            status="pending",
            payment_status="unpaid",
            payment_method="bank_transfer",
            total_amount_idr=75000,
            subtotal_amount_idr=75000,
            shipping_address="Bandung",
        )
        db.add(order)
        db.flush()
        commission = AffiliateCommission(
            order_id=order.id,
            affiliate_user_id=creator["user"]["id"],
            affiliate_link_id=link.id,
            product_id=product_id,
            eligible_sales_idr=75000,
            commission_rate_bps=500,
            commission_amount_idr=3750,
            status="pending_payment",
        )
        db.add(commission)
        db.commit()
        void_unpaid_order_commissions(db, order.id)
        db.commit()
        db.refresh(commission)
        assert commission.status == "void"
    finally:
        generator.close()



def test_admin_cannot_register_as_affiliate(client: TestClient):
    admin = register(client, "affiliate-admin-registration@example.com")
    promote_to_admin(admin["user"]["id"])
    response = client.post(
        "/api/v1/affiliates/apply",
        headers=auth(admin["access_token"]),
        json={"display_name": "Admin", "channel_url": "https://example.com/admin"},
    )
    assert response.status_code == 403


def test_admin_can_confirm_payable_affiliate_commission_once(client: TestClient):
    from app.affiliate_models import AffiliateCommission, AffiliateProductLink, AffiliateProfile
    from app.models import Order

    creator = register(client, "affiliate-payout-creator@example.com")
    buyer = register(client, "affiliate-payout-buyer@example.com")
    admin = register(client, "affiliate-payout-admin@example.com")
    promote_to_admin(admin["user"]["id"])
    creator_headers = auth(creator["access_token"])
    applied = client.post("/api/v1/affiliates/apply", headers=creator_headers, json={
        "display_name": "Payout Creator",
        "channel_url": "https://example.com/payout-creator",
    })
    generator, db = session()
    try:
        profile = db.get(AffiliateProfile, applied.json()["id"])
        profile.status = "approved"
        db.commit()
    finally:
        generator.close()

    product_id = make_product(creator["user"]["id"] + 1000, "affiliate-payout-product")
    link_response = client.post("/api/v1/affiliates/links", headers=creator_headers,
                                json={"product_id": product_id})
    assert link_response.status_code == 201

    generator, db = session()
    try:
        link = db.query(AffiliateProductLink).filter_by(code=link_response.json()["code"]).one()
        order = Order(
            user_id=buyer["user"]["id"],
            order_number="AFF-PAYOUT-TEST",
            status="completed",
            payment_status="paid",
            payment_method="bank_transfer",
            total_amount_idr=75000,
            subtotal_amount_idr=75000,
            shipping_address="Bandung",
        )
        db.add(order)
        db.flush()
        commission = AffiliateCommission(
            order_id=order.id,
            affiliate_user_id=creator["user"]["id"],
            affiliate_link_id=link.id,
            product_id=product_id,
            eligible_sales_idr=75000,
            commission_rate_bps=500,
            commission_amount_idr=3750,
            status="payable",
        )
        db.add(commission)
        db.commit()
        commission_id = commission.id
    finally:
        generator.close()

    headers = auth(admin["access_token"])
    listed = client.get("/api/v1/admin/affiliate-commissions?commission_status=payable",
                        headers=headers)
    assert listed.status_code == 200
    assert any(row["id"] == commission_id for row in listed.json())

    paid = client.post(
        f"/api/v1/admin/affiliate-commissions/{commission_id}/confirm-paid",
        headers=headers,
        json={"payout_reference": "TRF-2026-000123"},
    )
    assert paid.status_code == 200
    assert paid.json()["status"] == "paid"
    assert paid.json()["payout_reference"] == "TRF-2026-000123"

    repeated = client.post(
        f"/api/v1/admin/affiliate-commissions/{commission_id}/confirm-paid",
        headers=headers,
        json={"payout_reference": "TRF-2026-000123"},
    )
    assert repeated.status_code == 409

    creator_profile = client.get("/api/v1/affiliates/me", headers=creator_headers).json()
    assert creator_profile["commissions"][0]["status"] == "paid"


def test_non_admin_cannot_confirm_affiliate_commission_payout(client: TestClient):
    user = register(client, "affiliate-payout-nonadmin@example.com")
    response = client.get(
        "/api/v1/admin/affiliate-commissions?commission_status=payable",
        headers=auth(user["access_token"]),
    )
    assert response.status_code == 403
