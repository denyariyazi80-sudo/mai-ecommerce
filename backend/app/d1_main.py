"""Isolated FastAPI app for staged Cloudflare D1 API verification.

This intentionally exposes only endpoints already migrated to D1. It is not
the production marketplace app and must not replace app.main until all routers
have D1-native implementations.
"""
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware

from app.api.d1_auth import router as d1_auth_router
from app.api.d1_sellers_catalog import router as d1_sellers_catalog_router
from app.api.d1_cart import router as d1_cart_router
from app.api.d1_reviews import router as d1_reviews_router
from app.api.d1_orders import router as d1_orders_router
from app.api.d1_seller_orders import router as d1_seller_orders_router
from app.api.d1_payments import router as d1_payments_router
from app.api.d1_addresses import router as d1_addresses_router
from app.api.d1_admin import router as d1_admin_router
from app.api.d1_media import router as d1_media_router
from app.api.d1_bank_transfers import router as d1_bank_transfers_router
from app.api.d1_affiliates import router as d1_affiliates_router
from app.api.d1_rewards_games import router as d1_rewards_games_router
from app.api.d1_support import router as d1_support_router
from app.api.d1_seller_legal import router as d1_seller_legal_router
from app.api.d1_wallet import router as d1_wallet_router
from app.core.config import settings
from app.d1 import D1Database

app = FastAPI(
    title="RAMEIN D1 API (staging)",
    description="Isolated staging API for D1-native marketplace routes. Not the production Worker.",
    version="0.1.0",
    openapi_url="/api/v1/openapi.json",
    docs_url="/api/v1/docs",
    redoc_url="/api/v1/redoc",
)

app.include_router(d1_auth_router, prefix="/api/v1")
app.include_router(d1_sellers_catalog_router, prefix="/api/v1")
app.include_router(d1_cart_router, prefix="/api/v1")
app.include_router(d1_reviews_router, prefix="/api/v1")
app.include_router(d1_orders_router, prefix="/api/v1")
app.include_router(d1_seller_orders_router, prefix="/api/v1")
app.include_router(d1_payments_router, prefix="/api/v1")
app.include_router(d1_addresses_router, prefix="/api/v1")
app.include_router(d1_admin_router, prefix="/api/v1")
app.include_router(d1_media_router, prefix="/api/v1")
app.include_router(d1_bank_transfers_router, prefix="/api/v1")
app.include_router(d1_affiliates_router, prefix="/api/v1")
app.include_router(d1_rewards_games_router, prefix="/api/v1")
app.include_router(d1_support_router, prefix="/api/v1")
app.include_router(d1_seller_legal_router, prefix="/api/v1")
app.include_router(d1_wallet_router, prefix="/api/v1")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_origin_regex=(settings.cors_origin_regex if settings.app_env.lower() != "production" else None),
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "Idempotency-Key", "X-Requested-With"],
)


@app.get("/health", tags=["health"])
async def health():
    return {"status": "ok", "service": "ramein-d1-api-staging"}


@app.get("/ready", tags=["health"])
async def ready(request: Request):
    env = request.scope.get("env")
    binding = getattr(env, "DB", None) if env is not None else None
    if binding is None:
        raise HTTPException(status_code=503, detail="D1 binding is not configured")
    try:
        await D1Database(binding).first("SELECT 1 AS connected")
    except Exception as exc:
        raise HTTPException(status_code=503, detail="D1 is not ready") from exc
    return {"status": "ready", "database": "D1"}
