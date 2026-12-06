from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db import get_db
from app.dependencies import get_current_user
from app.models import Product, Store, User, WishlistItem
from app.schemas import WishlistItemResponse

router = APIRouter(prefix="/wishlist", tags=["buyer wishlist"])


def serialize_item(item: WishlistItem, product: Product) -> WishlistItemResponse:
    return WishlistItemResponse(
        product_id=product.id,
        product_name=product.name,
        slug=product.slug,
        price_idr=product.price_idr,
        stock_quantity=product.stock_quantity,
        created_at=item.created_at.isoformat(),
    )


@router.get("", response_model=list[WishlistItemResponse])
def list_wishlist(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.execute(
        select(WishlistItem, Product)
        .join(Product, Product.id == WishlistItem.product_id)
        .join(Store, Store.id == Product.store_id)
        .where(WishlistItem.user_id == current_user.id, Product.status == "active", Store.status == "active")
        .order_by(WishlistItem.created_at.desc())
    ).all()
    return [serialize_item(item, product) for item, product in rows]


@router.post("/{product_id}", response_model=WishlistItemResponse, status_code=status.HTTP_201_CREATED)
def add_to_wishlist(
    product_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    product = db.scalar(
        select(Product)
        .join(Store, Store.id == Product.store_id)
        .where(Product.id == product_id, Product.status == "active", Store.status == "active")
    )
    if product is None:
        raise HTTPException(status_code=404, detail="Active product not found")
    existing = db.scalar(
        select(WishlistItem).where(
            WishlistItem.user_id == current_user.id,
            WishlistItem.product_id == product_id,
        )
    )
    if existing is not None:
        raise HTTPException(status_code=409, detail="Product is already in your wishlist")
    item = WishlistItem(user_id=current_user.id, product_id=product_id)
    db.add(item)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Product is already in your wishlist")
    db.refresh(item)
    return serialize_item(item, product)


@router.delete("/{product_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_from_wishlist(
    product_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    item = db.scalar(
        select(WishlistItem).where(
            WishlistItem.user_id == current_user.id,
            WishlistItem.product_id == product_id,
        )
    )
    if item is None:
        raise HTTPException(status_code=404, detail="Wishlist item not found")
    db.delete(item)
    db.commit()
    return None
