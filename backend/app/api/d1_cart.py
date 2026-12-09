"""D1-native buyer cart and wishlist routes."""
from fastapi import APIRouter, Depends, HTTPException, status

from app.d1 import D1Database, get_d1
from app.d1_dependencies import get_current_user_d1
from app.schemas import CartItemCreate, CartItemUpdate, CartLineResponse, CartResponse, WishlistItemResponse

router = APIRouter(tags=["D1 buyer cart and wishlist"])


async def _cart_response(db: D1Database, user_id: int) -> CartResponse:
    rows = await db.all(
        """SELECT p.id AS product_id, p.name AS product_name, p.price_idr,
                  c.quantity, p.price_idr * c.quantity AS line_total_idr
           FROM cart_items c
           JOIN products p ON p.id = c.product_id
           JOIN stores s ON s.id = p.store_id
           WHERE c.user_id = ? AND p.status = 'active' AND s.status = 'active'
           ORDER BY c.id ASC""",
        (user_id,),
    )
    lines = [
        CartLineResponse(
            product_id=row["product_id"], product_name=row["product_name"],
            unit_price_idr=row["price_idr"], quantity=row["quantity"],
            line_total_idr=row["line_total_idr"],
        )
        for row in rows
    ]
    return CartResponse(
        items=lines,
        total_quantity=sum(line.quantity for line in lines),
        total_amount_idr=sum(line.line_total_idr for line in lines),
    )


@router.get("/cart", response_model=CartResponse)
async def get_cart(
    user: dict = Depends(get_current_user_d1),
    db: D1Database = Depends(get_d1),
):
    return await _cart_response(db, user["id"])


@router.post("/cart/items", response_model=CartResponse, status_code=status.HTTP_201_CREATED)
async def add_cart_item(
    payload: CartItemCreate,
    user: dict = Depends(get_current_user_d1),
    db: D1Database = Depends(get_d1),
):
    product = await db.first(
        """SELECT p.id, p.stock_quantity FROM products p
           JOIN stores s ON s.id = p.store_id
           WHERE p.id = ? AND p.status = 'active' AND s.status = 'active'""",
        (payload.product_id,),
    )
    if product is None:
        raise HTTPException(status_code=404, detail="Active product not found")
    if product["stock_quantity"] < payload.quantity:
        raise HTTPException(status_code=409, detail="Insufficient product stock")
    result = await db.run(
        """INSERT INTO cart_items (user_id, product_id, quantity)
           SELECT ?, p.id, ? FROM products p
           JOIN stores s ON s.id = p.store_id
           WHERE p.id = ? AND p.status = 'active' AND s.status = 'active'
             AND p.stock_quantity >= ?
           ON CONFLICT(user_id, product_id) DO UPDATE
             SET quantity = cart_items.quantity + excluded.quantity
             WHERE cart_items.quantity + excluded.quantity <= (
                 SELECT stock_quantity FROM products WHERE id = excluded.product_id
             )""",
        (user["id"], payload.quantity, payload.product_id, payload.quantity),
    )
    if result.meta.get("changes", 0) != 1:
        raise HTTPException(status_code=409, detail="Requested quantity exceeds available stock")
    return await _cart_response(db, user["id"])


@router.patch("/cart/items/{product_id}", response_model=CartResponse)
async def update_cart_item(
    product_id: int,
    payload: CartItemUpdate,
    user: dict = Depends(get_current_user_d1),
    db: D1Database = Depends(get_d1),
):
    existing = await db.first(
        "SELECT id FROM cart_items WHERE user_id = ? AND product_id = ?",
        (user["id"], product_id),
    )
    if existing is None:
        raise HTTPException(status_code=404, detail="Cart item not found")
    result = await db.run(
        """UPDATE cart_items SET quantity = ?
           WHERE user_id = ? AND product_id = ?
             AND EXISTS (
                 SELECT 1 FROM products p JOIN stores s ON s.id = p.store_id
                 WHERE p.id = ? AND p.status = 'active' AND s.status = 'active'
                   AND p.stock_quantity >= ?
             )""",
        (payload.quantity, user["id"], product_id, product_id, payload.quantity),
    )
    if result.meta.get("changes", 0) != 1:
        raise HTTPException(status_code=409, detail="Requested quantity exceeds available stock or product is unavailable")
    return await _cart_response(db, user["id"])


@router.delete("/cart/items/{product_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_cart_item(
    product_id: int,
    user: dict = Depends(get_current_user_d1),
    db: D1Database = Depends(get_d1),
):
    result = await db.run(
        "DELETE FROM cart_items WHERE user_id = ? AND product_id = ?",
        (user["id"], product_id),
    )
    if result.meta.get("changes", 0) != 1:
        raise HTTPException(status_code=404, detail="Cart item not found")
    return None


def _wishlist(row: dict) -> WishlistItemResponse:
    return WishlistItemResponse.model_validate(row)


@router.get("/wishlist", response_model=list[WishlistItemResponse])
async def list_wishlist(
    user: dict = Depends(get_current_user_d1),
    db: D1Database = Depends(get_d1),
):
    rows = await db.all(
        """SELECT p.id AS product_id, p.name AS product_name, p.slug,
                  p.price_idr, p.stock_quantity, w.created_at
           FROM wishlist_items w
           JOIN products p ON p.id = w.product_id
           JOIN stores s ON s.id = p.store_id
           WHERE w.user_id = ? AND p.status = 'active' AND s.status = 'active'
           ORDER BY w.created_at DESC""",
        (user["id"],),
    )
    return [_wishlist(row) for row in rows]


@router.post("/wishlist/{product_id}", response_model=WishlistItemResponse, status_code=201)
async def add_to_wishlist(
    product_id: int,
    user: dict = Depends(get_current_user_d1),
    db: D1Database = Depends(get_d1),
):
    product = await db.first(
        """SELECT p.id FROM products p JOIN stores s ON s.id = p.store_id
           WHERE p.id = ? AND p.status = 'active' AND s.status = 'active'""",
        (product_id,),
    )
    if product is None:
        raise HTTPException(status_code=404, detail="Active product not found")
    try:
        await db.run(
            "INSERT INTO wishlist_items (user_id, product_id) VALUES (?, ?)",
            (user["id"], product_id),
        )
    except Exception as exc:
        raise HTTPException(status_code=409, detail="Product is already in your wishlist") from exc
    row = await db.first(
        """SELECT p.id AS product_id, p.name AS product_name, p.slug,
                  p.price_idr, p.stock_quantity, w.created_at
           FROM wishlist_items w JOIN products p ON p.id = w.product_id
           WHERE w.user_id = ? AND w.product_id = ?""",
        (user["id"], product_id),
    )
    return _wishlist(row)


@router.delete("/wishlist/{product_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_from_wishlist(
    product_id: int,
    user: dict = Depends(get_current_user_d1),
    db: D1Database = Depends(get_d1),
):
    result = await db.run(
        "DELETE FROM wishlist_items WHERE user_id = ? AND product_id = ?",
        (user["id"], product_id),
    )
    if result.meta.get("changes", 0) != 1:
        raise HTTPException(status_code=404, detail="Wishlist item not found")
    return None
