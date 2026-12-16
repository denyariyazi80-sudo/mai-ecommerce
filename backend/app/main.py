from fastapi import FastAPI, HTTPException, Request
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from pathlib import Path
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.db import get_engine, hyperdrive_db_lock
from app.api.auth import router as auth_router
from app.api.sellers import router as sellers_router
from app.api.catalog import router as catalog_router
from app.api.admin import router as admin_router
from app.api.orders import router as orders_router
from app.api.seller_orders import router as seller_orders_router
from app.api.reviews import router as reviews_router
from app.api.wishlist import router as wishlist_router
from app.api.referrals import router as referrals_router
from app.api.seller_legal import router as seller_legal_router
from app.api.fee_policy import router as fee_policy_router
from app.api.payout_bank import router as payout_bank_router
from app.api.seller_wallet import router as seller_wallet_router
from app.api.addresses import router as addresses_router
from app.api.payments import router as payments_router
from app.api.payment_gateway import router as payment_gateway_router
from app.api.cod_remittances import router as cod_remittances_router
from app.api.accounting import router as accounting_router
from app.api.refunds import router as refunds_router
from app.api.order_cases import router as order_cases_router
from app.api.affiliates import router as affiliates_router
from app.api.rewards import router as rewards_router
from app.api.games import router as games_router
from app.api.support import router as support_router
from app.api.media import router as media_router
from app.api.ads import router as ads_router
from app.api.external_ads import router as external_ads_router
from app.api.business_hub import router as business_hub_router

from app.api.experience_reviews import router as experience_reviews_router
from app.api.logistics import router as logistics_router

MEDIA_DIR = Path(settings.media_dir).expanduser() if settings.media_dir else Path(__file__).resolve().parents[1] / "media"
if not settings.cloudflare_workers:
    MEDIA_DIR.mkdir(parents=True, exist_ok=True)

app = FastAPI(
    title="MAI E-Commerce API",
    description="API for the MAI multi-seller marketplace.",
    version="0.1.0",
    openapi_url="/api/v1/openapi.json",
    docs_url="/api/v1/docs",
    redoc_url="/api/v1/redoc",
)

app.include_router(auth_router, prefix="/api/v1")
app.include_router(sellers_router, prefix="/api/v1")
app.include_router(catalog_router, prefix="/api/v1")
app.include_router(admin_router, prefix="/api/v1")
app.include_router(orders_router, prefix="/api/v1")
app.include_router(seller_orders_router, prefix="/api/v1")
app.include_router(reviews_router, prefix="/api/v1")
app.include_router(wishlist_router, prefix="/api/v1")
app.include_router(referrals_router, prefix="/api/v1")
app.include_router(seller_legal_router, prefix="/api/v1")
app.include_router(fee_policy_router, prefix="/api/v1")
app.include_router(payout_bank_router, prefix="/api/v1")
app.include_router(seller_wallet_router, prefix="/api/v1")
app.include_router(addresses_router, prefix="/api/v1")
app.include_router(payments_router, prefix="/api/v1")
app.include_router(payment_gateway_router, prefix="/api/v1")
app.include_router(cod_remittances_router, prefix="/api/v1")
app.include_router(accounting_router, prefix="/api/v1")
app.include_router(refunds_router, prefix="/api/v1")
app.include_router(order_cases_router, prefix="/api/v1")
app.include_router(affiliates_router, prefix="/api/v1")
app.include_router(rewards_router, prefix="/api/v1")
app.include_router(games_router, prefix="/api/v1")
app.include_router(support_router, prefix="/api/v1")
app.include_router(media_router, prefix="/api/v1")
app.include_router(ads_router, prefix="/api/v1")
app.include_router(external_ads_router, prefix="/api/v1")
app.include_router(business_hub_router, prefix="/api/v1")

app.include_router(experience_reviews_router, prefix="/api/v1")
app.include_router(logistics_router, prefix="/api/v1")
if not settings.cloudflare_workers:
    app.mount("/media", StaticFiles(directory=str(MEDIA_DIR)), name="media")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_origin_regex=(settings.cors_origin_regex if settings.app_env.lower() != "production" else None),
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "Idempotency-Key"],
)


@app.get("/health", tags=["health"])
def health_check() -> dict[str, str]:
    """Lightweight process health check; does not imply database readiness."""
    return {"status": "ok", "service": "mai-ecommerce-api"}


@app.get("/ready", tags=["health"])
async def readiness_check(request: Request) -> dict[str, str]:
    """Check Cloudflare Hyperdrive without dispatching sync work to a thread pool."""
    engine = None
    env = request.scope.get("env")
    hyperdrive = getattr(env, "HYPERDRIVE", None) if env is not None else None
    try:
        if hyperdrive is not None:
            async with hyperdrive_db_lock:
                engine = get_engine(request)
                with engine.connect() as connection:
                    connection.execute(text("SELECT 1"))
        else:
            engine = get_engine(request)
            with engine.connect() as connection:
                connection.execute(text("SELECT 1"))
    except Exception as exc:
        import logging
        logging.getLogger(__name__).exception("RAMEIN database readiness check failed")
        raise HTTPException(status_code=503, detail=f"Database is not ready ({type(exc).__name__})") from exc
    finally:
        if engine is not None:
            try:
                engine.dispose()
            except Exception:
                import logging
                logging.getLogger(__name__).exception("RAMEIN database engine disposal failed")
    return {"status": "ready", "database": "connected"}


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
    if settings.app_env.lower() == "production":
        response.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
    return response

@app.get("/api/v1", tags=["system"])
def api_root() -> dict[str, str]:
    return {"name": "MAI E-Commerce API", "version": "v1"}
