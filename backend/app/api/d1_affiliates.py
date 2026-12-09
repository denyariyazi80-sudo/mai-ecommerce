"""D1-native affiliate creator onboarding and product-link tracking."""
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Query

from app.d1 import D1Database, get_d1
from app.d1_dependencies import get_current_user_d1
from app.affiliate_schemas import AffiliateApply, AffiliateLinkCreate, AffiliateReview

router = APIRouter(tags=["D1 affiliate creator center"])


async def _admin(user: dict = Depends(get_current_user_d1)) -> dict:
    if user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Administrator access is required")
    return user


@router.post("/affiliates/apply", status_code=201)
async def apply_affiliate(
    payload: AffiliateApply,
    user: dict = Depends(get_current_user_d1),
    db: D1Database = Depends(get_d1),
):
    if await db.first("SELECT id FROM affiliate_profiles WHERE user_id=?", (user["id"],)):
        raise HTTPException(status_code=409, detail="Affiliate application already exists")
    await db.run(
        "INSERT INTO affiliate_profiles(user_id, display_name, channel_url) VALUES (?, ?, ?)",
        (user["id"], payload.display_name.strip(), str(payload.channel_url)),
    )
    return await db.first("SELECT * FROM affiliate_profiles WHERE user_id=?", (user["id"],))


@router.get("/affiliates/me")
async def my_affiliate_profile(
    user: dict = Depends(get_current_user_d1),
    db: D1Database = Depends(get_d1),
):
    profile = await db.first("SELECT * FROM affiliate_profiles WHERE user_id=?", (user["id"],))
    if profile is None:
        return None
    links = await db.all(
        """SELECT l.id, l.product_id, l.code, l.click_count, p.slug AS product_slug,
                  p.name AS product_name
           FROM affiliate_product_links l JOIN products p ON p.id=l.product_id
           WHERE l.affiliate_user_id=? ORDER BY l.created_at DESC""",
        (user["id"],),
    )
    commissions = await db.all(
        """SELECT order_id, product_id, eligible_sales_idr, commission_rate_bps,
                  commission_amount_idr, status, created_at
           FROM affiliate_commissions WHERE affiliate_user_id=? ORDER BY created_at DESC""",
        (user["id"],),
    )
    return profile | {"links": links, "commissions": commissions}


@router.post("/affiliates/links", status_code=201)
async def create_product_link(
    payload: AffiliateLinkCreate,
    user: dict = Depends(get_current_user_d1),
    db: D1Database = Depends(get_d1),
):
    profile = await db.first(
        "SELECT id FROM affiliate_profiles WHERE user_id=? AND status='approved'",
        (user["id"],),
    )
    if profile is None:
        raise HTTPException(status_code=403, detail="Affiliate account must be approved first")
    product = await db.first(
        """SELECT p.id, p.slug, p.name, s.owner_user_id FROM products p
           JOIN stores s ON s.id=p.store_id
           WHERE p.id=? AND p.status='active' AND s.status='active'""",
        (payload.product_id,),
    )
    if product is None:
        raise HTTPException(status_code=404, detail="Active product not found")
    if product["owner_user_id"] == user["id"]:
        raise HTTPException(status_code=409, detail="Self-promotion is not eligible")
    link = await db.first(
        "SELECT * FROM affiliate_product_links WHERE affiliate_user_id=? AND product_id=?",
        (user["id"], payload.product_id),
    )
    if link is None:
        code = uuid4().hex[:12].upper()
        await db.run(
            "INSERT INTO affiliate_product_links(affiliate_user_id, product_id, code) VALUES (?, ?, ?)",
            (user["id"], payload.product_id, code),
        )
        link = await db.first(
            "SELECT * FROM affiliate_product_links WHERE affiliate_user_id=? AND product_id=?",
            (user["id"], payload.product_id),
        )
    return {
        "code": link["code"], "product_id": product["id"],
        "product_slug": product["slug"], "product_name": product["name"],
        "click_count": link["click_count"], "share_path": f"/r/{link['code']}",
    }


@router.get("/r/{code}")
async def track_affiliate_click(code: str, db: D1Database = Depends(get_d1)):
    link = await db.first(
        """SELECT l.*, p.slug, p.name FROM affiliate_product_links l
           JOIN affiliate_profiles a ON a.user_id=l.affiliate_user_id
           JOIN products p ON p.id=l.product_id
           JOIN stores s ON s.id=p.store_id
           WHERE l.code=? AND a.status='approved'
             AND p.status='active' AND s.status='active'""",
        (code.upper(),),
    )
    if link is None:
        raise HTTPException(status_code=404, detail="Affiliate product is unavailable")
    await db.run("UPDATE affiliate_product_links SET click_count=click_count+1 WHERE id=?", (link["id"],))
    return {
        "product_slug": link["slug"], "product_id": link["product_id"],
        "product_name": link["name"], "affiliate_code": link["code"],
    }


@router.get("/admin/affiliate-applications")
async def list_affiliate_applications(
    application_status: str = Query(default="pending_review"),
    _admin_user: dict = Depends(_admin),
    db: D1Database = Depends(get_d1),
):
    if application_status not in {"pending_review", "approved", "rejected"}:
        raise HTTPException(status_code=422, detail="Invalid affiliate status")
    return await db.all(
        "SELECT * FROM affiliate_profiles WHERE status=? ORDER BY created_at ASC",
        (application_status,),
    )


@router.post("/admin/affiliate-applications/{profile_id}/review")
async def review_affiliate_application(
    profile_id: int,
    payload: AffiliateReview,
    _admin_user: dict = Depends(_admin),
    db: D1Database = Depends(get_d1),
):
    row = await db.first("SELECT * FROM affiliate_profiles WHERE id=?", (profile_id,))
    if row is None:
        raise HTTPException(status_code=404, detail="Affiliate application not found")
    if row["status"] != "pending_review":
        raise HTTPException(status_code=409, detail="Affiliate application has already been reviewed")
    next_status = "approved" if payload.action == "approve" else "rejected"
    result = await db.run(
        """UPDATE affiliate_profiles SET status=?, commission_rate_bps=?
           WHERE id=? AND status='pending_review'""",
        (next_status, payload.commission_rate_bps, profile_id),
    )
    if result.meta.get("changes", 0) != 1:
        raise HTTPException(status_code=409, detail="Affiliate application status changed")
    return await db.first("SELECT * FROM affiliate_profiles WHERE id=?", (profile_id,))
