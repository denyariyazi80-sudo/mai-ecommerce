import pytest

from app.core.config import Settings


def test_production_rejects_default_jwt_secret():
    with pytest.raises(ValueError, match="JWT_SECRET_KEY"):
        Settings(app_env="production")


def test_production_rejects_short_jwt_secret():
    with pytest.raises(ValueError, match="JWT_SECRET_KEY"):
        Settings(app_env="production", jwt_secret_key="too-short-secret")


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
    )
    assert settings.app_env == "production"
