from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.dependencies import get_current_user
from app.models import Product, Store, User
from app.schemas import ProductCreate, ProductResponse

router = APIRouter(tags=["product catalog"])


@router.get("/products", response_model=list[ProductResponse])
def list_public_products(
    q: str | None = Query(default=None, min_length=1, max_length=100),
    category: str | None = Query(default=None, min_length=2, max_length=100),
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    statement = (
        select(Product)
        .join(Store, Product.store_id == Store.id)
        .where(Product.status == "active", Store.status == "active")
        .order_by(Product.created_at.desc())
        .offset(offset)
        .limit(limit)
    )
    if q:
        statement = statement.where(Product.name.ilike(f"%{q.strip()}%"))
    if category:
        statement = statement.where(Product.category_name == category.strip())
    return list(db.scalars(statement).all())


@router.get("/products/{slug}", response_model=ProductResponse)
def get_public_product(slug: str, db: Session = Depends(get_db)):
    product = db.scalar(
        select(Product)
        .join(Store, Product.store_id == Store.id)
        .where(
            Product.slug == slug,
            Product.status == "active",
            Store.status == "active",
        )
    )
    if product is None:
        raise HTTPException(status_code=404, detail="Product not found")
    return product


@router.post("/seller/products", response_model=ProductResponse, status_code=status.HTTP_201_CREATED)
def create_seller_product(
    payload: ProductCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if current_user.role != "seller":
        raise HTTPException(status_code=403, detail="Approved seller access is required")
    store = db.scalar(select(Store).where(Store.owner_user_id == current_user.id))
    if store is None or store.status != "active":
        raise HTTPException(status_code=403, detail="An active seller store is required")
    if db.scalar(select(Product).where(Product.slug == payload.slug)):
        raise HTTPException(status_code=409, detail="Product slug is already in use")

    product = Product(
        store_id=store.id,
        name=payload.name.strip(),
        slug=payload.slug,
        description=payload.description.strip(),
        category_name=payload.category_name.strip(),
        price_idr=payload.price_idr,
        stock_quantity=payload.stock_quantity,
        status="draft",
    )
    db.add(product)
    db.commit()
    db.refresh(product)
    return product


@router.get("/seller/products", response_model=list[ProductResponse])
def list_my_products(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if current_user.role != "seller":
        raise HTTPException(status_code=403, detail="Approved seller access is required")
    store = db.scalar(select(Store).where(Store.owner_user_id == current_user.id))
    if store is None:
        raise HTTPException(status_code=404, detail="Seller store not found")
    return list(
        db.scalars(
            select(Product).where(Product.store_id == store.id).order_by(Product.created_at.desc())
        ).all()
    )



@router.patch("/seller/products/{product_id}/status", response_model=ProductResponse)
def update_seller_product_status(
    product_id: int,
    payload: dict,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if current_user.role != "seller":
        raise HTTPException(status_code=403, detail="Approved seller access is required")
    status_value = payload.get("status")
    if status_value not in {"active", "archived"}:
        raise HTTPException(status_code=422, detail="Product status must be active or archived")
    store = db.scalar(select(Store).where(Store.owner_user_id == current_user.id))
    product = db.get(Product, product_id)
    if store is None or product is None or product.store_id != store.id:
        raise HTTPException(status_code=404, detail="Product not found")
    if status_value == "active" and product.stock_quantity < 1:
        raise HTTPException(status_code=409, detail="Add stock before publishing this product")
    product.status = status_value
    db.commit()
    db.refresh(product)
    return product
