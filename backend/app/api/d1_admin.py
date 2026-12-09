"""D1-native administrative seller onboarding review."""
from fastapi import APIRouter, Depends, HTTPException, Query

from app.d1 import D1Database, get_d1
from app.d1_dependencies import get_current_user_d1

router = APIRouter(prefix="/admin", tags=["D1 administration"])


async def _admin(user: dict = Depends(get_current_user_d1)) -> dict:
    if user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Administrator access is required")
    return user


@router.get("/seller-applications")
async def list_seller_applications(
    application_status: str = Query(default="pending"),
    _admin_user: dict = Depends(_admin),
    db: D1Database = Depends(get_d1),
):
    if application_status not in {"pending", "approved", "rejected"}:
        raise HTTPException(status_code=422, detail="Invalid application status")
    return await db.all(
        """SELECT a.*, u.email, u.username, u.full_name, u.phone,
                  l.nib_number, l.business_entity_type, l.kbli_code,
                  l.business_address, l.legal_status
           FROM seller_applications a
           JOIN users u ON u.id=a.user_id
           LEFT JOIN seller_legal_profiles l ON l.user_id=a.user_id
           WHERE a.status=? ORDER BY a.created_at ASC LIMIT 200""",
        (application_status,),
    )


@router.post("/seller-applications/{application_id}/review")
async def review_seller_application(
    application_id: int,
    action: str,
    note: str = "",
    admin_user: dict = Depends(_admin),
    db: D1Database = Depends(get_d1),
):
    if action not in {"approve", "reject"}:
        raise HTTPException(status_code=422, detail="Action must be approve or reject")
    row = await db.first(
        """SELECT a.*, l.id AS legal_profile_id, l.legal_status
           FROM seller_applications a
           LEFT JOIN seller_legal_profiles l ON l.user_id=a.user_id
           WHERE a.id=?""",
        (application_id,),
    )
    if row is None:
        raise HTTPException(status_code=404, detail="Seller application not found")
    if row["status"] != "pending":
        raise HTTPException(status_code=409, detail="Application has already been reviewed")
    if action == "approve" and (not row["legal_profile_id"] or row["legal_status"] != "verified"):
        raise HTTPException(status_code=409, detail="Seller NIB/legal profile must be verified before approval")

    next_status = "approved" if action == "approve" else "rejected"
    next_role = "seller" if action == "approve" else "buyer"
    results = await db.batch([
        (
            "UPDATE seller_applications SET status=? WHERE id=? AND status='pending'",
            (next_status, application_id),
        ),
        (
            """UPDATE users SET role=?
               WHERE id=? AND EXISTS (
                   SELECT 1 FROM seller_applications WHERE id=? AND status=?
               )""",
            (next_role, row["user_id"], application_id, next_status),
        ),
        (
            """UPDATE seller_legal_profiles
               SET verification_note=?, reviewed_by_user_id=?,
                   reviewed_at=strftime('%Y-%m-%dT%H:%M:%fZ','now')
               WHERE user_id=? AND EXISTS (
                   SELECT 1 FROM seller_applications WHERE id=? AND status=?
               )""",
            (note.strip()[:1000], admin_user["id"], row["user_id"], application_id, next_status),
        ),
    ])
    if not results or results[0].meta.get("changes", 0) != 1:
        raise HTTPException(status_code=409, detail="Application status changed; refresh and retry")
    return {"application_id": application_id, "status": next_status}


@router.post("/seller-applications/{application_id}/legal-review")
async def review_seller_legal_profile(
    application_id: int,
    action: str,
    note: str = "",
    admin_user: dict = Depends(_admin),
    db: D1Database = Depends(get_d1),
):
    if action not in {"verify", "reject"}:
        raise HTTPException(status_code=422, detail="Action must be verify or reject")
    row = await db.first(
        """SELECT a.user_id, a.status AS application_status, l.id AS legal_id
           FROM seller_applications a
           JOIN seller_legal_profiles l ON l.user_id=a.user_id
           WHERE a.id=?""",
        (application_id,),
    )
    if row is None:
        raise HTTPException(status_code=404, detail="Seller legal profile not found")
    if row["application_status"] != "pending":
        raise HTTPException(status_code=409, detail="Only pending seller applications can be reviewed")
    legal_status = "verified" if action == "verify" else "rejected"
    result = await db.run(
        """UPDATE seller_legal_profiles
           SET legal_status=?, verification_note=?, reviewed_by_user_id=?,
               reviewed_at=strftime('%Y-%m-%dT%H:%M:%fZ','now')
           WHERE id=? AND EXISTS (
               SELECT 1 FROM seller_applications WHERE id=? AND status='pending'
           )""",
        (legal_status, note.strip()[:1000], admin_user["id"], row["legal_id"], application_id),
    )
    if result.meta.get("changes", 0) != 1:
        raise HTTPException(status_code=409, detail="Legal profile status changed; refresh and retry")
    return {"application_id": application_id, "legal_status": legal_status}


@router.get("/dashboard/summary")
async def admin_dashboard_summary(
    _admin_user: dict = Depends(_admin),
    db: D1Database = Depends(get_d1),
):
    queries = {
        "users_total": "SELECT COUNT(*) AS value FROM users",
        "buyers_total": "SELECT COUNT(*) AS value FROM users WHERE role='buyer'",
        "sellers_total": "SELECT COUNT(*) AS value FROM users WHERE role='seller'",
        "seller_applications_pending": "SELECT COUNT(*) AS value FROM seller_applications WHERE status='pending'",
        "stores_active": "SELECT COUNT(*) AS value FROM stores WHERE status='active'",
        "products_total": "SELECT COUNT(*) AS value FROM products",
        "products_active": "SELECT COUNT(*) AS value FROM products WHERE status='active'",
        "orders_total": "SELECT COUNT(*) AS value FROM orders",
        "orders_pending": "SELECT COUNT(*) AS value FROM orders WHERE status='pending'",
        "orders_cancelled": "SELECT COUNT(*) AS value FROM orders WHERE status='cancelled'",
        "gross_order_value_idr": "SELECT COALESCE(SUM(total_amount_idr),0) AS value FROM orders WHERE status!='cancelled'",
    }
    summary = {}
    for key, sql in queries.items():
        row = await db.first(sql)
        summary[key] = int(row["value"] or 0)
    return summary


@router.get("/orders")
async def admin_list_orders(
    order_status: str | None = None,
    limit: int = 50,
    _admin_user: dict = Depends(_admin),
    db: D1Database = Depends(get_d1),
):
    allowed = {"pending", "processing", "shipped", "completed", "cancelled"}
    if order_status and order_status not in allowed:
        raise HTTPException(status_code=422, detail="Invalid order status")
    if limit < 1 or limit > 100:
        raise HTTPException(status_code=422, detail="Limit must be between 1 and 100")
    sql = """SELECT o.*, u.full_name AS buyer_name, u.email AS buyer_email
             FROM orders o JOIN users u ON u.id=o.user_id"""
    params = []
    if order_status:
        sql += " WHERE o.status=?"
        params.append(order_status)
    sql += " ORDER BY o.created_at DESC LIMIT ?"
    params.append(limit)
    return await db.all(sql, tuple(params))
