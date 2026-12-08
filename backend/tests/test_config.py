import pytest
from cryptography.fernet import Fernet

from app.core.config import Settings


def test_production_rejects_default_jwt_secret():
    with pytest.raises(ValueError, match="JWT_SECRET_KEY"):
        Settings(
            app_env="production",
            jwt_secret_key="development-only-change-this-secret",
            database_url="postgresql+psycopg://user:password@db.example.id:5432/mai",
        )


def test_production_rejects_short_jwt_secret():
    with pytest.raises(ValueError, match="JWT_SECRET_KEY"):
        Settings(
            app_env="production",
            jwt_secret_key="too-short-secret",
            database_url="postgresql+psycopg://user:password@db.example.id:5432/mai",
        )


def test_production_rejects_wildcard_cors():
    with pytest.raises(ValueError, match="Wildcard CORS"):
        Settings(
            app_env="production",
            jwt_secret_key="a-unique-production-secret-with-more-than-32-characters",
            cors_origins=["*"],
        )


def test_production_accepts_explicit_secure_settings():
    settings = Settings(
        app_env="production",
        jwt_secret_key="a-unique-production-secret-with-more-than-32-characters",
        cors_origins=["https://shop.example.id"],
        access_token_expire_minutes=30,
        database_url="postgresql+psycopg://user:password@db.example.id:5432/mai",
        payment_finish_url="https://shop.example.id/payment/finish",
        bank_account_encryption_key=Fernet.generate_key().decode("ascii"),
    )
    assert settings.app_env == "production"


def test_production_rejects_sqlite_database():
    with pytest.raises(ValueError, match="PostgreSQL"):
        Settings(
            app_env="production",
            jwt_secret_key="a-unique-production-secret-with-more-than-32-characters",
            cors_origins=["https://shop.example.id"],
            payment_finish_url="https://shop.example.id/payment/finish",
            bank_account_encryption_key=Fernet.generate_key().decode("ascii"),
        )


def test_production_rejects_http_payment_callback():
    with pytest.raises(ValueError, match="HTTPS"):
        Settings(
            app_env="production",
            jwt_secret_key="a-unique-production-secret-with-more-than-32-characters",
            cors_origins=["https://shop.example.id"],
            database_url="postgresql+psycopg://user:password@db.example.id:5432/mai",
            payment_finish_url="http://shop.example.id/payment/finish",
            bank_account_encryption_key=Fernet.generate_key().decode("ascii"),
        )


def test_media_directory_can_be_configured():
    settings = Settings(media_dir="/var/data/ramein-media")
    assert settings.media_dir == "/var/data/ramein-media"
