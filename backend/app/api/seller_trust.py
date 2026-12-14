from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import distinct, func, select
from sqlalchemy.orm import Session

from app.db import get_db
from app.experience_models import SellerExperienceReview
from app.models import Order, OrderItem, Product, SellerOrder, Store, User
from app.seller_legal_models import SellerLegalProfile

router = APIRouter(tags=["public seller trust profile"])


@router.get("/stores/{store_id}/trust-profile")
def get_store_trust_profile(store_id: int, db: Session = Depends(get_db)):
    """Public, privacy-safe seller profile built only from persisted marketplace data."""
    store = db.scalar(select(Store).where(Store.id == store_id, Store.status == "active"))
    if store is None:
        raise HTTPException(status_code=404, detail="Store not found")

    owner = db.get(User, store.owner_user_id)
    if owner is None or owner.status != "active":
        raise HTTPException(status_code=404, detail="Store not found")

    legal = db.scalar(
        select(SellerLegalProfile).where(SellerLegalProfile.user_id == owner.id)
    )
    completed_statuses = ("completed", "delivered")

    active_products = db.scalar(
        select(func.count(Product.id)).where(
            Product.store_id == store.id, Product.status == "active"
        )
    ) or 0

    sales_row = db.execute(
        select(
            func.coalesce(func.sum(OrderItem.quantity), 0),
            func.count(distinct(SellerOrder.id)),
            func.count(distinct(Order.user_id)),
        )
        .select_from(SellerOrder)
        .join(Order, Order.id == SellerOrder.order_id)
        .join(OrderItem, OrderItem.seller_order_id == SellerOrder.id)
        .where(
            SellerOrder.store_id == store.id,
            SellerOrder.status.in_(completed_statuses),
        )
    ).one()

    repeat_buyers = db.scalar(
        select(func.count())
        .select_from(
            select(Order.user_id)
            .join(SellerOrder, SellerOrder.order_id == Order.id)
            .where(
                SellerOrder.store_id == store.id,
                SellerOrder.status.in_(completed_statuses),
            )
            .group_by(Order.user_id)
            .having(func.count(distinct(SellerOrder.id)) > 1)
            .subquery()
        )
    ) or 0

    rating_row = db.execute(
        select(
            func.avg(SellerExperienceReview.rating),
            func.count(SellerExperienceReview.id),
        ).where(
            SellerExperienceReview.store_id == store.id,
            SellerExperienceReview.moderation_status == "published",
        )
    ).one()

    buyer_count = int(sales_row[2] or 0)
    return {
        "store": {
            "id": store.id,
            "name": store.name,
            "slug": store.slug,
            "description": store.description,
            "joined_at": store.created_at.isoformat() if store.created_at else None,
        },
        "seller": {
            "display_name": owner.full_name,
            "legal_verified": bool(legal and legal.legal_status == "verified"),
        },
        "statistics": {
            "active_products": int(active_products),
            "completed_units_sold": int(sales_row[0] or 0),
            "completed_orders": int(sales_row[1] or 0),
            "unique_buyers": buyer_count,
            "repeat_buyers": int(repeat_buyers),
            "repeat_buyer_rate": round(repeat_buyers / buyer_count * 100, 1) if buyer_count else 0.0,
        },
        "reputation": {
            "average_rating": round(float(rating_row[0]), 2) if rating_row[0] is not None else None,
            "review_count": int(rating_row[1] or 0),
        },
        "trust": {
            "seller_identity_status": "account_active",
            "legal_status": legal.legal_status if legal else "missing",
        },
    }
