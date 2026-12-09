"""D1-native product review endpoints."""
from fastapi import APIRouter, Depends, HTTPException, Query

from app.d1 import D1Database, get_d1
from app.d1_dependencies import get_current_user_d1
from app.schemas import ProductReviewCreate, ProductReviewResponse

router = APIRouter(tags=["D1 product reviews"])


@router.get("/products/{product_id}/reviews", response_model=list[ProductReviewResponse])
async def list_product_reviews(
    product_id: int,
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    db: D1Database = Depends(get_d1),
):
    product = await db.first("SELECT id FROM products WHERE id = ? AND status = 'active'", (product_id,))
    if product is None:
        raise HTTPException(status_code=404, detail="Product not found")
    rows = await db.all(
        """SELECT id, product_id, user_id, rating, title, comment, created_at
           FROM product_reviews WHERE product_id = ?
           ORDER BY created_at DESC LIMIT ? OFFSET ?""",
        (product_id, limit, offset),
    )
    return [ProductReviewResponse.model_validate(row) for row in rows]


@router.post("/products/{product_id}/reviews", response_model=ProductReviewResponse, status_code=201)
async def create_product_review(
    product_id: int,
    payload: ProductReviewCreate,
    user: dict = Depends(get_current_user_d1),
    db: D1Database = Depends(get_d1),
):
    product = await db.first("SELECT id FROM products WHERE id = ?", (product_id,))
    if product is None:
        raise HTTPException(status_code=404, detail="Product not found")
    order = await db.first(
        """SELECT o.id FROM orders o
           JOIN order_items oi ON oi.order_id = o.id
           JOIN seller_orders so ON so.id = oi.seller_order_id
           WHERE o.order_number = ? AND o.user_id = ?
             AND oi.product_id = ? AND so.status = 'completed'
           LIMIT 1""",
        (payload.order_number, user["id"], product_id),
    )
    if order is None:
        raise HTTPException(
            status_code=403,
            detail="A completed purchase is required to review this product",
        )
    try:
        await db.run(
            """INSERT INTO product_reviews
               (product_id, order_id, user_id, rating, title, comment)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (product_id, order["id"], user["id"], payload.rating,
             payload.title.strip(), payload.comment.strip()),
        )
    except Exception as exc:
        raise HTTPException(status_code=409, detail="You have already reviewed this product") from exc
    row = await db.first(
        """SELECT id, product_id, user_id, rating, title, comment, created_at
           FROM product_reviews WHERE user_id = ? AND product_id = ?""",
        (user["id"], product_id),
    )
    return ProductReviewResponse.model_validate(row)
