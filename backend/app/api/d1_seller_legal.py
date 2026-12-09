"""D1-native seller legal profile submission and verification."""
from fastapi import APIRouter, Depends, HTTPException, Query

from app.d1 import D1Database, get_d1
from app.d1_dependencies import get_current_user_d1
from app.seller_legal_schemas import SellerLegalProfileUpsert, SellerLegalReviewRequest

router = APIRouter(tags=["D1 seller legal verification"])


@router.put("/seller/legal-profile")
async def submit_seller_legal_profile(
    payload: SellerLegalProfileUpsert,
    user: dict = Depends(get_current_user_d1),
    db: D1Database = Depends(get_d1),
):
    if user["role"] not in {"buyer", "seller"}:
        raise HTTPException(status_code=403, detail="Seller applicant access is required")
    profile = await db.first("SELECT * FROM seller_legal_profiles WHERE user_id=?", (user["id"],))
    if profile and profile["legal_status"] == "verified":
        raise HTTPException(status_code=409, detail="Verified legal profile is locked; contact support")
    values = (
        payload.nib_number, payload.business_entity_type, payload.kbli_code,
        payload.business_address.strip(), user["id"],
    )
    if profile:
        try:
            await db.run(
                """UPDATE seller_legal_profiles
                   SET nib_number=?, business_entity_type=?, kbli_code=?, business_address=?,
                       legal_status='pending_review', verification_note=NULL,
                       reviewed_by_user_id=NULL, reviewed_at=NULL,
                       submitted_at=strftime('%Y-%m-%dT%H:%M:%fZ','now')
                   WHERE user_id=?""",
                values,
            )
        except Exception as exc:
            raise HTTPException(status_code=409, detail="NIB is already registered") from exc
    else:
        try:
            await db.run(
                """INSERT INTO seller_legal_profiles
                   (nib_number,business_entity_type,kbli_code,business_address,user_id)
                   VALUES (?,?,?,?,?)""",
                values,
            )
        except Exception as exc:
            raise HTTPException(status_code=409, detail="NIB is already registered") from exc
    return await db.first("SELECT * FROM seller_legal_profiles WHERE user_id=?", (user["id"],))


@router.get("/seller/legal-profile")
async def get_my_seller_legal_profile(
    user: dict = Depends(get_current_user_d1),
    db: D1Database = Depends(get_d1),
):
    row = await db.first("SELECT * FROM seller_legal_profiles WHERE user_id=?", (user["id"],))
    if row is None:
        raise HTTPException(status_code=404, detail="Seller legal profile not found")
    return row


@router.get("/admin/seller-legal-profiles")
async def list_seller_legal_profiles(
    legal_status: str = Query(default="pending_review"),
    user: dict = Depends(get_current_user_d1),
    db: D1Database = Depends(get_d1),
):
    if user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Administrator access is required")
    if legal_status not in {"pending_review", "verified", "rejected"}:
        raise HTTPException(status_code=422, detail="Invalid legal status")
    return await db.all(
        "SELECT * FROM seller_legal_profiles WHERE legal_status=? ORDER BY submitted_at ASC",
        (legal_status,),
    )


@router.post("/admin/seller-legal-profiles/{profile_id}/verify")
async def verify_seller_legal_profile(
    profile_id: int,
    payload: SellerLegalReviewRequest,
    user: dict = Depends(get_current_user_d1),
    db: D1Database = Depends(get_d1),
):
    return await _review(profile_id, "verified", payload.note or "", user, db)


@router.post("/admin/seller-legal-profiles/{profile_id}/reject")
async def reject_seller_legal_profile(
    profile_id: int,
    payload: SellerLegalReviewRequest,
    user: dict = Depends(get_current_user_d1),
    db: D1Database = Depends(get_d1),
):
    if not payload.note:
        raise HTTPException(status_code=422, detail="A rejection reason is required")
    return await _review(profile_id, "rejected", payload.note, user, db)


async def _review(profile_id: int, next_status: str, note: str, user: dict, db: D1Database):
    if user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Administrator access is required")
    result = await db.run(
        """UPDATE seller_legal_profiles
           SET legal_status=?, verification_note=?, reviewed_by_user_id=?,
               reviewed_at=strftime('%Y-%m-%dT%H:%M:%fZ','now')
           WHERE id=? AND legal_status='pending_review'""",
        (next_status, note.strip()[:500], user["id"], profile_id),
    )
    if result.meta.get("changes", 0) != 1:
        raise HTTPException(status_code=404, detail="Pending seller legal profile not found")
    return await db.first("SELECT * FROM seller_legal_profiles WHERE id=?", (profile_id,))
