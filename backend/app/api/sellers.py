from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.dependencies import get_current_user
from app.models import SellerApplication, Store, User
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
