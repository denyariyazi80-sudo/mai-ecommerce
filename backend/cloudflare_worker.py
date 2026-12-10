"""Cloudflare Python Worker entrypoint for the RAMEIN FastAPI application.

Cloudflare Worker bindings are not process environment variables. Copy the
per-deployment bindings into application settings before importing FastAPI.
R2 is deliberately optional: core marketplace APIs can run without media
storage; product-image uploads return a clear 503 until R2 is configured.
"""
import json

from cryptography.fernet import Fernet
from workers import asgi, env

from app.core.config import settings


def _binding(name: str, default=None):
    value = getattr(env, name, default)
    return value if value not in (None, "") else default


def _configure_worker_settings() -> None:
    settings.app_env = str(_binding("APP_ENV", "production"))
    settings.cloudflare_workers = True
    settings.jwt_secret_key = str(_binding("JWT_SECRET_KEY", ""))
    settings.bank_account_encryption_key = _binding("BANK_ACCOUNT_ENCRYPTION_KEY")
    # R2 is optional for the first launch. Do not prevent API startup when
    # the account has not activated R2; media upload route will return 503.
    settings.r2_public_base_url = _binding("R2_PUBLIC_BASE_URL")
    settings.midtrans_server_key = _binding("MIDTRANS_SERVER_KEY")
    settings.midtrans_client_key = _binding("MIDTRANS_CLIENT_KEY")
    settings.midtrans_is_production = str(_binding("MIDTRANS_IS_PRODUCTION", "false")).lower() == "true"
    settings.payment_finish_url = str(_binding("PAYMENT_FINISH_URL", "https://ramein.denyariyazi80.workers.dev/"))
    settings.access_token_expire_minutes = int(_binding("ACCESS_TOKEN_EXPIRE_MINUTES", "30"))
    # Email delivery for password recovery uses the Resend API from Workers.
    settings.email_api_key = _binding("EMAIL_API_KEY")
    settings.email_from = _binding("EMAIL_FROM")

    origins = _binding("CORS_ORIGINS", '["https://ramein.denyariyazi80.workers.dev"]')
    if isinstance(origins, str):
        try:
            origins = json.loads(origins)
        except json.JSONDecodeError as exc:
            raise RuntimeError("CORS_ORIGINS must be a JSON array of HTTPS origins") from exc
    if not isinstance(origins, list) or not origins or any(
        not isinstance(origin, str) or not origin.startswith("https://") for origin in origins
    ):
        raise RuntimeError("CORS_ORIGINS must contain explicit HTTPS origins")
    settings.cors_origins = origins

    if settings.app_env.lower() == "production":
        if len(settings.jwt_secret_key) < 32:
            raise RuntimeError("Set Worker secret JWT_SECRET_KEY (minimum 32 characters)")
        if not settings.bank_account_encryption_key:
            raise RuntimeError("Set Worker secret BANK_ACCOUNT_ENCRYPTION_KEY")
        try:
            Fernet(settings.bank_account_encryption_key.encode("ascii"))
        except (ValueError, UnicodeEncodeError) as exc:
            raise RuntimeError("BANK_ACCOUNT_ENCRYPTION_KEY must be a valid Fernet key") from exc
        if settings.r2_public_base_url and not settings.r2_public_base_url.startswith("https://"):
            raise RuntimeError("R2_PUBLIC_BASE_URL must use HTTPS when R2 media storage is enabled")


_configure_worker_settings()

from app.main import app  # noqa: E402

Default = asgi.entrypoint(app)
