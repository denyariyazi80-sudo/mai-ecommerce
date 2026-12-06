def test_buyer_cannot_upload_product_media(client):
    registered = client.post("/api/v1/auth/register", json={
        "email": "media-buyer@example.com", "full_name": "Media Buyer",
        "password": "strong-password-123"
    })
    headers = {"Authorization": f"Bearer {registered.json()['access_token']}"}
    response = client.post("/api/v1/seller/media/products", headers=headers,
        files={"file": ("image.jpg", b"\xff\xd8\xfffake", "image/jpeg")})
    assert response.status_code == 403


def test_product_media_rejects_unsupported_file_type(client):
    registered = client.post("/api/v1/auth/register", json={
        "email": "media-buyer-2@example.com", "full_name": "Media Buyer Two",
        "password": "strong-password-123"
    })
    headers = {"Authorization": f"Bearer {registered.json()['access_token']}"}
    response = client.post("/api/v1/seller/media/products", headers=headers,
        files={"file": ("script.svg", b"<svg></svg>", "image/svg+xml")})
    assert response.status_code == 403
