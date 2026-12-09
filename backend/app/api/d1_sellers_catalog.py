"""D1-native seller, store, and product catalog routes."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.d1 import D1Database, get_d1
from app.d1_dependencies import get_current_user_d1
from app.schemas import (
    ProductCreate, ProductResponse, ProductStatusUpdate, ProductUpdate,
    SellerApplicationCreate, SellerApplicationResponse, SellerProgramPreferencesUpdate,
    StoreCreate, StoreResponse,
)

router = APIRouter(tags=["D1 seller and product catalog"])


def _product(row: dict) -> ProductResponse:
    return ProductResponse.model_validate(row)


def _store(row: dict) -> StoreResponse:
    return StoreResponse.model_validate(row)


async def _seller_store(db: D1Database, user_id: int) -> dict:
    store = await db.first("SELECT * FROM stores WHERE owner_user_id = ?", (user_id,))
    if store is None or store["status"] != "active":
        raise HTTPException(status_code=404, detail="Seller store not found")
    return store


@router.get("/products", response_model=list[ProductResponse])
async def list_public_products(
    q: str | None = Query(default=None, min_length=1, max_length=100),
    category: str | None = Query(default=None, min_length=2, max_length=100),
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    db: D1Database = Depends(get_d1),
):
    sql = """SELECT p.* FROM products p
             JOIN stores s ON s.id = p.store_id
             WHERE p.status = 'active' AND s.status = 'active'"""
    params: list = []
    if q:
        sql += " AND p.name LIKE ? COLLATE NOCASE"
        params.append(f"%{q.strip()}%")
    if category:
        sql += " AND p.category_name = ?"
        params.append(category.strip())
    sql += " ORDER BY p.created_at DESC LIMIT ? OFFSET ?"
    params.extend([limit, offset])
    return [_product(row) for row in await db.all(sql, tuple(params))]


@router.get("/products/{slug}", response_model=ProductResponse)
async def get_public_product(slug: str, db: D1Database = Depends(get_d1)):
    row = await db.first(
        """SELECT p.* FROM products p JOIN stores s ON s.id = p.store_id
           WHERE p.slug = ? AND p.status = 'active' AND s.status = 'active'""",
        (slug,),
    )
    if row is None:
        raise HTTPException(status_code=404, detail="Product not found")
    return _product(row)


@router.post("/seller/applications", response_model=SellerApplicationResponse, status_code=201)
async def apply_to_be_seller(
    payload: SellerApplicationCreate,
    user: dict = Depends(get_current_user_d1),
    db: D1Database = Depends(get_d1),
):
    if user["role"] != "buyer":
        raise HTTPException(status_code=409, detail="Only buyer accounts can apply")
    existing = await db.first(
        "SELECT * FROM seller_applications WHERE user_id = ?", (user["id"],)
    )
    if existing and existing["status"] in {"pending", "approved"}:
        raise HTTPException(status_code=409, detail="An active seller application already exists")
    values = (
        payload.business_name.strip(), payload.contact_phone.strip(),
        payload.description.strip(), payload.store_name.strip(),
        ", ".join(payload.product_categories), int(payload.mall_opt_in),
        int(payload.homepage_ads_opt_in), int(payload.game_promotion_opt_in),
        ", ".join(payload.event_interests), user["id"],
    )
    if existing:
        await db.run(
            """UPDATE seller_applications SET business_name=?, contact_phone=?, description=?,
               store_name=?, product_categories=?, mall_opt_in=?, homepage_ads_opt_in=?,
               game_promotion_opt_in=?, event_interests=?, status='pending' WHERE user_id=?""",
            values,
        )
    else:
        await db.run(
            """INSERT INTO seller_applications
               (business_name, contact_phone, description, store_name, product_categories,
                mall_opt_in, homepage_ads_opt_in, game_promotion_opt_in, event_interests, user_id)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            values,
        )
    return await get_my_seller_application(user, db)


@router.get("/seller/applications/me", response_model=SellerApplicationResponse)
async def get_my_seller_application(
    user: dict = Depends(get_current_user_d1),
    db: D1Database = Depends(get_d1),
):
    row = await db.first(
        """SELECT a.*, COALESCE(l.legal_status, 'missing') AS legal_status, l.nib_number
           FROM seller_applications a
           LEFT JOIN seller_legal_profiles l ON l.user_id = a.user_id
           WHERE a.user_id = ?""",
        (user["id"],),
    )
    if row is None:
        raise HTTPException(status_code=404, detail="Seller application not found")
    return SellerApplicationResponse.model_validate(row)


@router.put("/seller/program-preferences", response_model=SellerApplicationResponse)
async def update_seller_program_preferences(
    payload: SellerProgramPreferencesUpdate,
    user: dict = Depends(get_current_user_d1),
    db: D1Database = Depends(get_d1),
):
    if user["role"] != "seller":
        raise HTTPException(status_code=403, detail="Approved seller access is required")
    allowed = {"bazaar", "flash_sale", "live_shopping", "seasonal_campaign"}
    if set(payload.event_interests) - allowed:
        raise HTTPException(status_code=422, detail="Unsupported event interest")
    result = await db.run(
        """UPDATE seller_applications SET mall_opt_in=?, homepage_ads_opt_in=?,
           game_promotion_opt_in=?, event_interests=?
           WHERE user_id=? AND status='approved'""",
        (int(payload.mall_opt_in), int(payload.homepage_ads_opt_in),
         int(payload.game_promotion_opt_in), ", ".join(payload.event_interests), user["id"]),
    )
    if result.meta.get("changes", 0) != 1:
        raise HTTPException(status_code=404, detail="Approved seller application not found")
    return await get_my_seller_application(user, db)


@router.post("/seller/stores", response_model=StoreResponse, status_code=201)
async def create_store(
    payload: StoreCreate,
    user: dict = Depends(get_current_user_d1),
    db: D1Database = Depends(get_d1),
):
    if user["role"] != "seller":
        raise HTTPException(status_code=403, detail="Approved seller access is required")
    if await db.first("SELECT id FROM stores WHERE owner_user_id = ?", (user["id"],)):
        raise HTTPException(status_code=409, detail="This seller already has a store")
    try:
        await db.run(
            "INSERT INTO stores (owner_user_id, name, slug, description, status) VALUES (?, ?, ?, ?, 'active')",
            (user["id"], payload.name.strip(), payload.slug, payload.description.strip()),
        )
    except Exception as exc:
        raise HTTPException(status_code=409, detail="Store slug is already in use") from exc
    row = await db.first("SELECT * FROM stores WHERE owner_user_id = ?", (user["id"],))
    return _store(row)


@router.get("/stores/{slug}", response_model=StoreResponse)
async def get_public_store(slug: str, db: D1Database = Depends(get_d1)):
    row = await db.first("SELECT * FROM stores WHERE slug = ? AND status = 'active'", (slug,))
    if row is None:
        raise HTTPException(status_code=404, detail="Store not found")
    return _store(row)


@router.get("/seller/stores/me", response_model=StoreResponse)
async def get_my_store(
    user: dict = Depends(get_current_user_d1),
    db: D1Database = Depends(get_d1),
):
    if user["role"] != "seller":
        raise HTTPException(status_code=403, detail="Approved seller access is required")
    return _store(await _seller_store(db, user["id"]))


@router.post("/seller/products", response_model=ProductResponse, status_code=201)
async def create_seller_product(
    payload: ProductCreate,
    user: dict = Depends(get_current_user_d1),
    db: D1Database = Depends(get_d1),
):
    if user["role"] != "seller":
        raise HTTPException(status_code=403, detail="Approved seller access is required")
    store = await _seller_store(db, user["id"])
    try:
        await db.run(
            """INSERT INTO products
               (store_id, name, slug, description, image_url, category_name,
                price_idr, stock_quantity, status)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'draft')""",
            (store["id"], payload.name.strip(), payload.slug, payload.description.strip(),
             payload.image_url, payload.category_name.strip(), payload.price_idr, payload.stock_quantity),
        )
    except Exception as exc:
        raise HTTPException(status_code=409, detail="Product slug is already in use") from exc
    row = await db.first("SELECT * FROM products WHERE slug = ?", (payload.slug,))
    return _product(row)


@router.get("/seller/products", response_model=list[ProductResponse])
async def list_my_products(
    user: dict = Depends(get_current_user_d1),
    db: D1Database = Depends(get_d1),
):
    if user["role"] != "seller":
        raise HTTPException(status_code=403, detail="Approved seller access is required")
    store = await _seller_store(db, user["id"])
    return [_product(row) for row in await db.all(
        "SELECT * FROM products WHERE store_id = ? ORDER BY created_at DESC", (store["id"],)
    )]


@router.patch("/seller/products/{product_id}", response_model=ProductResponse)
async def update_seller_product(
    product_id: int,
    payload: ProductUpdate,
    user: dict = Depends(get_current_user_d1),
    db: D1Database = Depends(get_d1),
):
    if user["role"] != "seller":
        raise HTTPException(status_code=403, detail="Approved seller access is required")
    store = await _seller_store(db, user["id"])
    product = await db.first(
        "SELECT * FROM products WHERE id = ? AND store_id = ?", (product_id, store["id"])
    )
    if product is None:
        raise HTTPException(status_code=404, detail="Product not found")
    changes = payload.model_dump(exclude_unset=True)
    if not changes:
        raise HTTPException(status_code=422, detail="At least one product field must be updated")
    if "slug" in changes and changes["slug"] != product["slug"]:
        if await db.first("SELECT id FROM products WHERE slug = ?", (changes["slug"],)):
            raise HTTPException(status_code=409, detail="Product slug is already in use")
    if changes.get("stock_quantity", product["stock_quantity"]) == 0 and product["status"] == "active":
        changes["status"] = "draft"
    allowed_fields = {
        "name", "slug", "description", "image_url", "category_name",
        "price_idr", "stock_quantity", "status",
    }
    changes = {key: (value.strip() if isinstance(value, str) else value)
               for key, value in changes.items() if key in allowed_fields}
    assignments = ", ".join(f"{key} = ?" for key in changes)
    try:
        await db.run(
            f"UPDATE products SET {assignments} WHERE id = ? AND store_id = ?",
            (*changes.values(), product_id, store["id"]),
        )
    except Exception as exc:
        raise HTTPException(status_code=409, detail="Product slug is already in use") from exc
    return _product(await db.first("SELECT * FROM products WHERE id = ?", (product_id,)))


@router.patch("/seller/products/{product_id}/status", response_model=ProductResponse)
async def update_seller_product_status(
    product_id: int,
    payload: ProductStatusUpdate,
    user: dict = Depends(get_current_user_d1),
    db: D1Database = Depends(get_d1),
):
    if user["role"] != "seller":
        raise HTTPException(status_code=403, detail="Approved seller access is required")
    store = await _seller_store(db, user["id"])
    product = await db.first(
        "SELECT * FROM products WHERE id = ? AND store_id = ?", (product_id, store["id"])
    )
    if product is None:
        raise HTTPException(status_code=404, detail="Product not found")
    if payload.status == "active" and product["stock_quantity"] < 1:
        raise HTTPException(status_code=409, detail="Add stock before publishing this product")
    await db.run(
        "UPDATE products SET status = ? WHERE id = ? AND store_id = ?",
        (payload.status, product_id, store["id"]),
    )
    return _product(await db.first("SELECT * FROM products WHERE id = ?", (product_id,)))
