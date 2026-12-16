from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db import get_db
from app.dependencies import get_current_user
from app.models import Store, User

router = APIRouter(tags=["seller media"])
MEDIA_DIR = Path(settings.media_dir).expanduser() if settings.media_dir else Path(__file__).resolve().parents[2] / "media"
if not settings.cloudflare_workers:
    MEDIA_DIR.mkdir(parents=True, exist_ok=True)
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
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if current_user.role != "seller":
        raise HTTPException(status_code=403, detail="Seller access is required")
    store = db.scalar(select(Store).where(Store.owner_user_id == current_user.id))
    if store is None or store.status != "active":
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

    filename = f"{uuid4().hex}{extension}"
    env = request.scope.get("env")
    r2_binding = getattr(env, "RAMEIN_MEDIA", None) if env is not None else None

    if r2_binding is not None:
        # Validate the public URL before writing, so a missing setting cannot
        # leave an uploaded object that the API cannot return to the client.
        if not settings.r2_public_base_url:
            raise HTTPException(status_code=503, detail="URL publik media belum dikonfigurasi")
        try:
            await r2_binding.put(
                f"products/{filename}",
                data,
                httpMetadata={
                    "contentType": content_type,
                    "cacheControl": "public, max-age=31536000, immutable",
                },
            )
        except Exception as exc:
            import logging
            logging.getLogger(__name__).exception("Cloudflare R2 product image upload failed")
            raise HTTPException(status_code=502, detail="Gagal menyimpan gambar produk ke penyimpanan media") from exc
        image_url = f"{settings.r2_public_base_url.rstrip('/')}/products/{filename}"
    elif settings.r2_bucket_name:
        # Compatibility path for non-Workers deployments using the S3 API.
        try:
            import boto3

            client = boto3.client(
                "s3",
                endpoint_url=settings.r2_endpoint_url,
                aws_access_key_id=settings.r2_access_key_id,
                aws_secret_access_key=settings.r2_secret_access_key,
                region_name="auto",
            )
            client.put_object(
                Bucket=settings.r2_bucket_name,
                Key=f"products/{filename}",
                Body=data,
                ContentType=content_type,
                CacheControl="public, max-age=31536000, immutable",
            )
        except Exception as exc:
            import logging
            logging.getLogger(__name__).exception("S3-compatible media upload failed")
            raise HTTPException(status_code=502, detail="Gagal menyimpan gambar produk ke penyimpanan media") from exc
        image_url = f"{settings.r2_public_base_url.rstrip('/')}/products/{filename}"
    else:
        if settings.app_env.lower() == "production":
            raise HTTPException(
                status_code=503,
                detail="Penyimpanan gambar permanen belum dikonfigurasi. Hubungi administrator RAMEIN.",
            )
        (MEDIA_DIR / filename).write_bytes(data)
        image_url = f"/media/{filename}"

    return {"image_url": image_url, "filename": filename, "size_bytes": len(data)}
