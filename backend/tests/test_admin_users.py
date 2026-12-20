from fastapi.testclient import TestClient

from app.main import app


def _make_admin(client: TestClient, email: str = "users-admin@example.com"):
    from app.db import get_db
    from app.models import User

    registered = client.post("/api/v1/auth/register", json={
        "email": email,
        "full_name": "Users Admin",
        "password": "strong-password-123",
    })
    db_generator = app.dependency_overrides[get_db]()
    db = next(db_generator)
    try:
        db.get(User, registered.json()["user"]["id"]).role = "admin"
        db.commit()
    finally:
        db_generator.close()
    return registered.json()["access_token"]


def test_admin_users_endpoint_requires_admin(client: TestClient):
    buyer = client.post("/api/v1/auth/register", json={
        "email": "users-buyer-auth@example.com",
        "full_name": "Users Buyer",
        "password": "strong-password-123",
    }).json()
    headers = {"Authorization": f"Bearer {buyer['access_token']}"}
    assert client.get("/api/v1/admin/users", headers=headers).status_code == 403
    assert client.get("/api/v1/admin/users").status_code == 401


def test_admin_can_list_and_filter_users_without_exposing_password_hash(client: TestClient):
    from app.db import get_db
    from app.models import User

    buyer = client.post("/api/v1/auth/register", json={
        "email": "directory-buyer@example.com",
        "full_name": "Directory Buyer",
        "password": "strong-password-123",
    }).json()
    seller = client.post("/api/v1/auth/register", json={
        "email": "directory-seller@example.com",
        "full_name": "Directory Seller",
        "password": "strong-password-123",
    }).json()

    db_generator = app.dependency_overrides[get_db]()
    db = next(db_generator)
    try:
        db.get(User, seller["user"]["id"]).role = "seller"
        db.commit()
    finally:
        db_generator.close()

    token = _make_admin(client)
    headers = {"Authorization": f"Bearer {token}"}
    response = client.get("/api/v1/admin/users?limit=100", headers=headers)
    assert response.status_code == 200
    rows = response.json()
    assert any(row["email"] == "directory-buyer@example.com" and row["role"] == "buyer" for row in rows)
    assert any(row["email"] == "directory-seller@example.com" and row["role"] == "seller" for row in rows)
    assert all("password_hash" not in row and "password" not in row for row in rows)

    filtered = client.get("/api/v1/admin/users?role=seller&q=Directory", headers=headers)
    assert filtered.status_code == 200
    assert len(filtered.json()) == 1
    assert filtered.json()[0]["id"] == seller["user"]["id"]

    assert client.get("/api/v1/admin/users?role=unknown", headers=headers).status_code == 422
    assert client.get("/api/v1/admin/users?limit=101", headers=headers).status_code == 422
    assert client.get("/api/v1/admin/users?offset=-1", headers=headers).status_code == 422
