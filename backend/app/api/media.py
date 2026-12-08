from pathlib import Path
from uuid import uuid4
from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.db import get_db
from app.dependencies import get_current_user
from app.models import Store, User
from app.core.config import settings

router = APIRouter(tags=["seller media"])
MEDIA_DIR = Path(settings.media_dir).expanduser() if settings.media_dir else Path(__file__).resolve().parents[2] / "media"
MEDIA_DIR.mkdir(parents=True, exist_ok=True)
MAX_IMAGE_BYTES = 5 * 1024 * 1024
ALLOWED_TYPES = {"image/jpeg": (".jpg", b"\xff\xd8\xff"), "image/png": (".png", b"\x89PNG\r\n\x1a\n"), "image/webp": (".webp", b"RIFF")}

@router.post("/seller/media/products", status_code=status.HTTP_201_CREATED)
async def upload_product_image(request: Request, file: UploadFile = File(...), current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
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
    (MEDIA_DIR / filename).write_bytes(data)
    return {"image_url": str(request.base_url).rstrip("/") + f"/media/{filename}", "filename": filename, "size_bytes": len(data)}
