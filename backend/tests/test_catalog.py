from fastapi.testclient import TestClient


def test_public_catalog_returns_empty_list_when_no_active_products(client: TestClient):
    response = client.get("/api/v1/products")
    assert response.status_code == 200
    assert response.json() == []


def test_public_product_detail_returns_not_found_for_unknown_slug(client: TestClient):
    response = client.get("/api/v1/products/not-a-real-product")
    assert response.status_code == 404


def test_buyer_cannot_create_seller_product(client: TestClient):
    registered = client.post(
        "/api/v1/auth/register",
        json={
            "email": "catalog-buyer@example.com",
            "full_name": "Catalog Buyer",
            "password": "strong-password-123",
        },
    )
    token = registered.json()["access_token"]
    response = client.post(
        "/api/v1/seller/products",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "name": "Produk Contoh",
            "slug": "produk-contoh",
            "price_idr": 99000,
            "stock_quantity": 10,
        },
    )
    assert response.status_code == 403


def test_buyer_cannot_update_seller_product(client: TestClient):
    registered = client.post(
        "/api/v1/auth/register",
        json={
            "email": "catalog-update-buyer@example.com",
            "full_name": "Catalog Update Buyer",
            "password": "strong-password-123",
        },
    )
    token = registered.json()["access_token"]
    response = client.patch(
        "/api/v1/seller/products/1",
        headers={"Authorization": f"Bearer {token}"},
        json={"price_idr": 100000},
    )
    assert response.status_code == 403


def test_product_update_rejects_invalid_values():
    from app.schemas import ProductUpdate
    import pytest
    from pydantic import ValidationError

    with pytest.raises(ValidationError):
        ProductUpdate(price_idr=0)
    with pytest.raises(ValidationError):
        ProductUpdate(stock_quantity=-1)


def test_product_image_url_must_use_https():
    from app.schemas import ProductCreate
    import pytest
    from pydantic import ValidationError

    base = {
        "name": "Produk Foto",
        "slug": "produk-foto",
        "price_idr": 50000,
        "stock_quantity": 3,
    }
    assert ProductCreate(**base).image_url is None
    assert ProductCreate(**base, image_url="https://cdn.example.com/product.jpg").image_url == "https://cdn.example.com/product.jpg"
    with pytest.raises(ValidationError):
        ProductCreate(**base, image_url="http://insecure.example.com/product.jpg")
    with pytest.raises(ValidationError):
        ProductCreate(**base, image_url="javascript:alert(1)")
