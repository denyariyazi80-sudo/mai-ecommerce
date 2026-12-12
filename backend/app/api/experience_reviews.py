from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db import get_db
from app.dependencies import get_current_user
from app.experience_models import DeliveryExperienceReview, SellerExperienceReview
from app.models import Order, OrderItem, Product, ProductReview, SellerOrder, Store, User

router = APIRouter(tags=["buyer experience reviews"])


class ExperienceReviewCreate(BaseModel):
    seller_order_id: int = Field(gt=0)
    product_ratings: dict[int, int] = Field(min_length=1, max_length=30)
    seller_rating: int = Field(ge=1, le=5)
    seller_communication_rating: int = Field(ge=1, le=5)
    seller_fulfillment_rating: int = Field(ge=1, le=5)
    seller_comment: str = Field(default="", max_length=2000)
    delivery_rating: int = Field(ge=1, le=5)
    delivery_punctuality_rating: int = Field(ge=1, le=5)
    delivery_handling_rating: int = Field(ge=1, le=5)
    courier_attitude_rating: int = Field(ge=1, le=5)
    delivery_comment: str = Field(default="", max_length=2000)


@router.get("/reviews/eligible")
def eligible_reviews(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.execute(
        select(SellerOrder, Order.order_number)
        .join(Order, Order.id == SellerOrder.order_id)
        .where(Order.user_id == user.id, SellerOrder.status.in_(["completed", "delivered"]))
        .order_by(SellerOrder.created_at.desc())
    ).all()
    result = []
    for seller_order, order_number in rows:
        seller_review = db.scalar(select(SellerExperienceReview.id).where(
            SellerExperienceReview.seller_order_id == seller_order.id,
            SellerExperienceReview.buyer_user_id == user.id,
        ))
        delivery_review = db.scalar(select(DeliveryExperienceReview.id).where(
            DeliveryExperienceReview.seller_order_id == seller_order.id,
            DeliveryExperienceReview.buyer_user_id == user.id,
        ))
        if seller_review and delivery_review:
            continue
        lines = db.scalars(select(OrderItem).where(OrderItem.seller_order_id == seller_order.id)).all()
        result.append({
            "seller_order_id": seller_order.id,
            "order_number": order_number,
            "store_id": seller_order.store_id,
            "courier_name": seller_order.courier_name or "Belum ditentukan",
            "tracking_number": seller_order.tracking_number,
            "status": seller_order.status,
            "products": [{"product_id": line.product_id, "product_name": line.product_name} for line in lines],
            "seller_reviewed": bool(seller_review),
            "delivery_reviewed": bool(delivery_review),
        })
    return result


@router.post("/seller-orders/{seller_order_id}/experience-review", status_code=201)
def submit_experience_review(
    seller_order_id: int,
    payload: ExperienceReviewCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if payload.seller_order_id != seller_order_id:
        raise HTTPException(status_code=422, detail="Seller order id does not match request path")
    seller_order = db.get(SellerOrder, seller_order_id)
    if seller_order is None:
        raise HTTPException(status_code=404, detail="Seller order not found")
    order = db.get(Order, seller_order.order_id)
    if order is None or order.user_id != user.id:
        raise HTTPException(status_code=404, detail="Order not found")
    if seller_order.status not in {"completed", "delivered"}:
        raise HTTPException(status_code=409, detail="Review is available after delivery is completed")
    existing_seller = db.scalar(select(SellerExperienceReview.id).where(
        SellerExperienceReview.seller_order_id == seller_order.id,
        SellerExperienceReview.buyer_user_id == user.id,
    ))
    existing_delivery = db.scalar(select(DeliveryExperienceReview.id).where(
        DeliveryExperienceReview.seller_order_id == seller_order.id,
        DeliveryExperienceReview.buyer_user_id == user.id,
    ))
    if existing_seller or existing_delivery:
        raise HTTPException(status_code=409, detail="This order has already been reviewed")
    lines = db.scalars(select(OrderItem).where(OrderItem.seller_order_id == seller_order.id)).all()
    purchased = {line.product_id for line in lines}
    if not purchased or set(payload.product_ratings.keys()) != purchased:
        raise HTTPException(status_code=422, detail="Rate every product in this seller order exactly once")
    for product_id, rating in payload.product_ratings.items():
        if rating < 1 or rating > 5:
            raise HTTPException(status_code=422, detail="Product ratings must be between 1 and 5")
        existing = db.scalar(select(ProductReview.id).where(
            ProductReview.user_id == user.id, ProductReview.product_id == product_id,
        ))
        # A legacy product review must not block a buyer from reviewing the seller
        # and courier for this completed seller order. Keep the existing product
        # review and only create one when this buyer has not rated the product yet.
    for line in lines:
        existing_product_review = db.scalar(select(ProductReview.id).where(
            ProductReview.user_id == user.id, ProductReview.product_id == line.product_id,
        ))
        if existing_product_review:
            continue
        db.add(ProductReview(
            product_id=line.product_id, order_id=order.id, user_id=user.id,
            rating=payload.product_ratings[line.product_id], title="Ulasan pembelian",
            comment="",
        ))
    db.add(SellerExperienceReview(
        seller_order_id=seller_order.id, order_id=order.id, store_id=seller_order.store_id,
        buyer_user_id=user.id, rating=payload.seller_rating,
        communication_rating=payload.seller_communication_rating,
        fulfillment_rating=payload.seller_fulfillment_rating,
        comment=payload.seller_comment.strip(),
    ))
    db.add(DeliveryExperienceReview(
        seller_order_id=seller_order.id, buyer_user_id=user.id,
        courier_name=seller_order.courier_name or "Belum ditentukan",
        rating=payload.delivery_rating,
        punctuality_rating=payload.delivery_punctuality_rating,
        handling_rating=payload.delivery_handling_rating,
        courier_attitude_rating=payload.courier_attitude_rating,
        comment=payload.delivery_comment.strip(),
    ))
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Review already exists or conflicts with an existing product review")
    return {"status": "submitted", "seller_order_id": seller_order.id, "message": "Terima kasih. Ulasan Anda berhasil disimpan."}



class ReviewModerationUpdate(BaseModel):
    moderation_status: str = Field(pattern=r"^(published|hidden)$")


@router.get("/stores/{store_id}/reviews")
def list_store_experience_reviews(store_id: int, db: Session = Depends(get_db)):
    store = db.get(Store, store_id)
    if store is None or store.status != "active":
        raise HTTPException(status_code=404, detail="Store not found")
    rows = db.scalars(
        select(SellerExperienceReview)
        .where(SellerExperienceReview.store_id == store_id, SellerExperienceReview.moderation_status == "published")
        .order_by(SellerExperienceReview.created_at.desc())
        .limit(100)
    ).all()
    published_filter = (
        SellerExperienceReview.store_id == store_id,
        SellerExperienceReview.moderation_status == "published",
    )
    average = db.scalar(select(func.avg(SellerExperienceReview.rating)).where(*published_filter))
    review_count = db.scalar(select(func.count(SellerExperienceReview.id)).where(*published_filter)) or 0
    return {
        "store_id": store_id,
        "average_rating": round(float(average), 2) if average is not None else None,
        "review_count": int(review_count),
        "reviews": [{
            "id": row.id, "rating": row.rating,
            "communication_rating": row.communication_rating,
            "fulfillment_rating": row.fulfillment_rating,
            "comment": row.comment, "created_at": row.created_at.isoformat(),
        } for row in rows],
    }


@router.get("/admin/reviews")
def admin_review_queue(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if user.role != "admin":
        raise HTTPException(status_code=403, detail="Administrator access is required")
    seller_rows = db.scalars(select(SellerExperienceReview).order_by(SellerExperienceReview.created_at.desc()).limit(300)).all()
    delivery_rows = db.scalars(select(DeliveryExperienceReview).order_by(DeliveryExperienceReview.created_at.desc()).limit(300)).all()
    return {
        "seller_reviews": [{
            "id": row.id, "seller_order_id": row.seller_order_id, "store_id": row.store_id,
            "buyer_user_id": row.buyer_user_id, "rating": row.rating, "comment": row.comment,
            "moderation_status": row.moderation_status, "created_at": row.created_at.isoformat(),
        } for row in seller_rows],
        "delivery_reviews": [{
            "id": row.id, "seller_order_id": row.seller_order_id, "buyer_user_id": row.buyer_user_id,
            "courier_name": row.courier_name, "rating": row.rating, "comment": row.comment,
            "moderation_status": row.moderation_status, "created_at": row.created_at.isoformat(),
        } for row in delivery_rows],
    }


@router.patch("/admin/reviews/{review_type}/{review_id}")
def moderate_experience_review(
    review_type: str,
    review_id: int,
    payload: ReviewModerationUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if user.role != "admin":
        raise HTTPException(status_code=403, detail="Administrator access is required")
    model = {"seller": SellerExperienceReview, "delivery": DeliveryExperienceReview}.get(review_type)
    if model is None:
        raise HTTPException(status_code=404, detail="Review type not found")
    review = db.get(model, review_id)
    if review is None:
        raise HTTPException(status_code=404, detail="Review not found")
    review.moderation_status = payload.moderation_status
    db.commit()
    return {"id": review.id, "review_type": review_type, "moderation_status": review.moderation_status}
