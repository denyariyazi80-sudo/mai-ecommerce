from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db import get_db
from app.dependencies import get_current_user
from app.models import CartItem, OrderItem, Product, ProductReview, SellerApplication, SellerOrder, Store, User
from app.seller_legal_models import SellerLegalProfile
from app.schemas import (
    SellerApplicationCreate,
    SellerApplicationResponse,
    SellerProgramPreferencesUpdate,
    StoreCreate,
    StoreResponse,
)

router = APIRouter(tags=["seller and stores"])


@router.post(
    "/seller/applications",
    response_model=SellerApplicationResponse,
    status_code=status.HTTP_201_CREATED,
)
def apply_to_be_seller(
    payload: SellerApplicationCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if current_user.role != "buyer":
        raise HTTPException(status_code=409, detail="Only buyer accounts can apply")
    existing = db.scalar(
        select(SellerApplication).where(SellerApplication.user_id == current_user.id)
    )
    if existing and existing.status in {"pending", "approved"}:
        raise HTTPException(status_code=409, detail="An active seller application already exists")

    if existing:
        existing.business_name = payload.business_name.strip()
        existing.contact_phone = payload.contact_phone.strip()
        existing.description = payload.description.strip()
        existing.store_name = payload.store_name.strip()
        existing.product_categories = ", ".join(payload.product_categories)
        existing.mall_opt_in = payload.mall_opt_in
        existing.homepage_ads_opt_in = payload.homepage_ads_opt_in
        existing.game_promotion_opt_in = payload.game_promotion_opt_in
        existing.event_interests = ", ".join(payload.event_interests)
        existing.status = "pending"
        application = existing
    else:
        application = SellerApplication(
            user_id=current_user.id,
            business_name=payload.business_name.strip(),
            contact_phone=payload.contact_phone.strip(),
            description=payload.description.strip(),
            store_name=payload.store_name.strip(),
            product_categories=", ".join(payload.product_categories),
            mall_opt_in=payload.mall_opt_in,
            homepage_ads_opt_in=payload.homepage_ads_opt_in,
            game_promotion_opt_in=payload.game_promotion_opt_in,
            event_interests=", ".join(payload.event_interests),
            status="pending",
        )
        db.add(application)

    db.commit()
    db.refresh(application)
    return application


@router.get("/seller/applications/me", response_model=SellerApplicationResponse)
def get_my_seller_application(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    application = db.scalar(
        select(SellerApplication).where(SellerApplication.user_id == current_user.id)
    )
    if application is None:
        raise HTTPException(status_code=404, detail="Seller application not found")
    return application


@router.put("/seller/program-preferences", response_model=SellerApplicationResponse)
def update_seller_program_preferences(
    payload: SellerProgramPreferencesUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if current_user.role != "seller":
        raise HTTPException(status_code=403, detail="Approved seller access is required")
    application = db.scalar(
        select(SellerApplication).where(
            SellerApplication.user_id == current_user.id,
            SellerApplication.status == "approved",
        )
    )
    if application is None:
        raise HTTPException(status_code=404, detail="Approved seller application not found")
    allowed_events = {"bazaar", "flash_sale", "live_shopping", "seasonal_campaign"}
    invalid_events = set(payload.event_interests) - allowed_events
    if invalid_events:
        raise HTTPException(status_code=422, detail="Unsupported event interest")
    application.mall_opt_in = payload.mall_opt_in
    application.homepage_ads_opt_in = payload.homepage_ads_opt_in
    application.game_promotion_opt_in = payload.game_promotion_opt_in
    application.event_interests = ", ".join(payload.event_interests)
    db.commit()
    db.refresh(application)
    return application


@router.post("/seller/stores", response_model=StoreResponse, status_code=status.HTTP_201_CREATED)
def create_store(
    payload: StoreCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if current_user.role != "seller":
        raise HTTPException(status_code=403, detail="Approved seller access is required")
    existing_store = db.scalar(
        select(Store).where(Store.owner_user_id == current_user.id)
    )
    if existing_store:
        raise HTTPException(status_code=409, detail="This seller already has a store")
    existing_slug = db.scalar(select(Store).where(Store.slug == payload.slug))
    if existing_slug:
        raise HTTPException(status_code=409, detail="Store slug is already in use")

    store = Store(
        owner_user_id=current_user.id,
        name=payload.name.strip(),
        slug=payload.slug,
        description=payload.description.strip(),
        status="active",
    )
    db.add(store)
    db.commit()
    db.refresh(store)
    return store


@router.get("/stores/{slug}", response_model=StoreResponse)
def get_public_store(slug: str, db: Session = Depends(get_db)):
    store = db.scalar(
        select(Store).where(Store.slug == slug, Store.status == "active")
    )
    if store is None:
        raise HTTPException(status_code=404, detail="Store not found")
    return store


@router.get("/stores/id/{store_id}/profile")
def get_public_store_profile_by_id(store_id: int, db: Session = Depends(get_db)):
    store = db.get(Store, store_id)
    if store is None or store.status != "active":
        raise HTTPException(status_code=404, detail="Store not found")
    return get_public_store_profile(store.slug, db)


@router.get("/stores/{slug}/profile")
def get_public_store_profile(slug: str, db: Session = Depends(get_db)):
    """Return a public store profile with metrics calculated from recorded activity.

    Metrics that RAMEIN does not yet collect (followers, following, chat SLA,
    likes, repeat-buyer count) are returned as null; never fabricate them.
    """
    store = db.scalar(select(Store).where(Store.slug == slug, Store.status == "active"))
    if store is None:
        raise HTTPException(status_code=404, detail="Store not found")

    product_count = db.scalar(
        select(func.count(Product.id)).where(Product.store_id == store.id, Product.status == "active")
    ) or 0
    sold_quantity = db.scalar(
        select(func.coalesce(func.sum(OrderItem.quantity), 0))
        .join(SellerOrder, SellerOrder.id == OrderItem.seller_order_id)
        .where(
            OrderItem.store_id == store.id,
            SellerOrder.store_id == store.id,
            SellerOrder.status == "completed",
        )
    ) or 0
    current_cart_lines = db.scalar(
        select(func.count(CartItem.id))
        .join(Product, CartItem.product_id == Product.id)
        .where(Product.store_id == store.id)
    ) or 0
    review_count = db.scalar(
        select(func.count(ProductReview.id))
        .join(Product, ProductReview.product_id == Product.id)
        .where(Product.store_id == store.id)
    ) or 0
    average_rating = db.scalar(
        select(func.avg(ProductReview.rating))
        .join(Product, ProductReview.product_id == Product.id)
        .where(Product.store_id == store.id)
    )
    legal = db.scalar(select(SellerLegalProfile).where(SellerLegalProfile.user_id == store.owner_user_id))
    application = db.scalar(select(SellerApplication).where(SellerApplication.user_id == store.owner_user_id))
    owner = db.get(User, store.owner_user_id)
    store_created_at = store.created_at
    seller_joined_at = owner.created_at if owner else None
    now = datetime.now(timezone.utc)
    if store_created_at and store_created_at.tzinfo is None:
        store_created_at = store_created_at.replace(tzinfo=timezone.utc)
    if seller_joined_at and seller_joined_at.tzinfo is None:
        seller_joined_at = seller_joined_at.replace(tzinfo=timezone.utc)
    years_selling = max(0, now.year - store_created_at.year - ((now.month, now.day) < (store_created_at.month, store_created_at.day))) if store_created_at else None

    return {
        "store": {
            "id": store.id,
            "name": store.name,
            "slug": store.slug,
            "description": store.description or (application.description if application else ""),
            "status": store.status,
            "joined_at": seller_joined_at.isoformat() if seller_joined_at else None,
            "store_created_at": store_created_at.isoformat() if store_created_at else None,
            "years_selling": years_selling,
            "nib_masked": (("*" * 9) + legal.nib_number[-4:]) if legal and legal.nib_number else None,
            "legal_status": legal.legal_status if legal else "missing",
        },
        "metrics": {
            "followers": None,
            "following": None,
            "repeat_buyers": None,
            "sold_quantity_completed": int(sold_quantity),
            "current_cart_lines": int(current_cart_lines),
            "likes": None,
            "rating_average": round(float(average_rating), 2) if average_rating is not None else None,
            "rating_count": int(review_count),
            "chat_performance_percent": None,
            "active_product_count": int(product_count),
        },
        "metric_availability": {
            "followers": "not_collected",
            "following": "not_collected",
            "repeat_buyers": "not_collected",
            "likes": "not_collected",
            "chat_performance_percent": "not_collected",
            "sold_quantity_completed": "completed_seller_orders_only",
            "current_cart_lines": "current_cart_rows_not_lifetime_events",
            "rating": "calculated_from_product_reviews",
            "active_product_count": "calculated_from_active_products",
        },
    }



@router.get("/seller/stores/me", response_model=StoreResponse)
def get_my_store(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if current_user.role != "seller":
        raise HTTPException(status_code=403, detail="Approved seller access is required")
    store = db.scalar(select(Store).where(Store.owner_user_id == current_user.id))
    if store is None:
        raise HTTPException(status_code=404, detail="Seller store not found")
    return store
