"""D1/R2-native seller product media upload."""
from uuid import uuid4

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile, status

from app.core.config import settings
from app.d1 import D1Database, get_d1
from app.d1_dependencies import get_current_user_d1

router = APIRouter(tags=["D1 seller media"])

MAX_IMAGE_BYTES = 5 * 1024 * 1024
ALLOWED_TYPES = {
    "image/jpeg": (".jpg", b"\xff\xd8\xff"),
    "image/png": (".png", b"\x89PNG\r\n\x1a\n"),
    "image/webp": (".webp", b"RIFF"),
}


@router.post("/seller/media/products", status_code=status.HTTP_201_CREATED)
async def upload_product_image(
    request: Request,
    file: UploadFile = File(...),
    user: dict = Depends(get_current_user_d1),
    db: D1Database = Depends(get_d1),
):
    if user["role"] != "seller":
        raise HTTPException(status_code=403, detail="Seller access is required")
    store = await db.first(
        "SELECT id FROM stores WHERE owner_user_id=? AND status='active'",
        (user["id"],),
    )
    if store is None:
        raise HTTPException(status_code=403, detail="An active seller store is required")
    content_type = (file.content_type or "").lower()
    if content_type not in ALLOWED_TYPES:
        raise HTTPException(status_code=415, detail="Only JPEG, PNG, and WebP images are allowed")
    data = await file.read(MAX_IMAGE_BYTES + 1)
    await file.close()
    if not data or len(data) > MAX_IMAGE_BYTES:
        raise HTTPException(status_code=413, detail="Image must be smaller than 5 MB")
    extension, signature = ALLOWED_TYPES[content_type]
    if not data.startswith(signature) or (content_type == "image/webp" and data[8:12] != b"WEBP"):
        raise HTTPException(status_code=415, detail="Image content does not match its file type")

    env = request.scope.get("env")
    bucket = getattr(env, "RAMEIN_MEDIA", None) if env is not None else None
    if bucket is None:
        raise HTTPException(status_code=503, detail="Cloudflare R2 binding RAMEIN_MEDIA is not configured")
    if not settings.r2_public_base_url or not settings.r2_public_base_url.startswith("https://"):
        raise HTTPException(status_code=503, detail="Public HTTPS media URL is not configured")
    filename = f"{uuid4().hex}{extension}"
    key = f"products/{filename}"
    try:
        await bucket.put(
            key,
            data,
            httpMetadata={
                "contentType": content_type,
                "cacheControl": "public, max-age=31536000, immutable",
            },
            customMetadata={"seller_user_id": str(user["id"]), "store_id": str(store["id"])},
        )
    except Exception as exc:
        raise HTTPException(status_code=502, detail="Failed to store product image in Cloudflare R2") from exc
    return {
        "image_url": f"{settings.r2_public_base_url.rstrip('/')}/{key}",
        "filename": filename,
        "size_bytes": len(data),
    }
