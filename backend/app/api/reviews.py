from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.dependencies import get_current_user
from app.models import Order, OrderItem, Product, ProductReview, SellerOrder, User
from app.schemas import ProductReviewCreate, ProductReviewResponse

router = APIRouter(tags=["product reviews"])


@router.get("/products/{product_id}/reviews", response_model=list[ProductReviewResponse])
def list_product_reviews(
    product_id: int,
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    product = db.get(Product, product_id)
    if product is None or product.status != "active":
        raise HTTPException(status_code=404, detail="Product not found")
    reviews = db.scalars(
        select(ProductReview)
        .where(ProductReview.product_id == product_id)
        .order_by(ProductReview.created_at.desc())
        .offset(offset)
        .limit(limit)
    ).all()
    return [
        ProductReviewResponse(
            id=item.id, product_id=item.product_id, user_id=item.user_id,
            rating=item.rating, title=item.title, comment=item.comment,
            created_at=item.created_at.isoformat(),
        )
        for item in reviews
    ]


@router.post(
    "/products/{product_id}/reviews",
    response_model=ProductReviewResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_product_review(
    product_id: int,
    payload: ProductReviewCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    product = db.get(Product, product_id)
    if product is None:
        raise HTTPException(status_code=404, detail="Product not found")
    order = db.scalar(
        select(Order)
        .join(OrderItem, OrderItem.order_id == Order.id)
        .join(SellerOrder, SellerOrder.id == OrderItem.seller_order_id)
        .where(
            Order.order_number == payload.order_number,
            Order.user_id == current_user.id,
            OrderItem.product_id == product_id,
            SellerOrder.status == "completed",
        )
    )
    if order is None:
        raise HTTPException(status_code=403, detail="A completed purchase is required to review this product")
    existing = db.scalar(
        select(ProductReview).where(
            ProductReview.user_id == current_user.id,
            ProductReview.product_id == product_id,
        )
    )
    if existing is not None:
        raise HTTPException(status_code=409, detail="You have already reviewed this product")
    review = ProductReview(
        product_id=product_id,
        order_id=order.id,
        user_id=current_user.id,
        rating=payload.rating,
        title=payload.title.strip(),
        comment=payload.comment.strip(),
    )
    db.add(review)
    db.commit()
    db.refresh(review)
    return ProductReviewResponse(
        id=review.id, product_id=review.product_id, user_id=review.user_id,
        rating=review.rating, title=review.title, comment=review.comment,
        created_at=review.created_at.isoformat(),
    )
