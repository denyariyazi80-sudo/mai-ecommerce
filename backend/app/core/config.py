from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_env: str = "development"
    database_url: str = "sqlite:///./mai_ecommerce.db"
    cors_origins: list[str] = ["http://localhost:5173"]
    cors_origin_regex: str = r"^https://[a-z0-9-]+-\d+\.app\.github\.dev$"
    jwt_secret_key: str = "development-only-change-this-secret"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    bank_account_encryption_key: str | None = None
    midtrans_server_key: str | None = None
    midtrans_client_key: str | None = None
    midtrans_is_production: bool = False
    payment_finish_url: str = "http://localhost:5173/"

    @model_validator(mode="after")
    def validate_production_security(self):
        if self.app_env.lower() == "production":
            if self.jwt_secret_key == "development-only-change-this-secret" or len(self.jwt_secret_key) < 32:
                raise ValueError("Production requires a unique JWT_SECRET_KEY with at least 32 characters")
            if "*" in self.cors_origins:
                raise ValueError("Wildcard CORS origins are not allowed in production")
            if self.access_token_expire_minutes > 60 or self.access_token_expire_minutes < 5:
                raise ValueError("Production access token expiry must be between 5 and 60 minutes")
        return self

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()
