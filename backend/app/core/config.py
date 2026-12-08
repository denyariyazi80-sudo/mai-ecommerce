from pydantic import model_validator
from cryptography.fernet import Fernet
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_env: str = "development"
    database_url: str = "sqlite:///./mai_ecommerce.db"
    # Optional persistent directory for uploaded product images (e.g. /var/data/ramein-media).
    media_dir: str | None = None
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
    smtp_host: str | None = None
    smtp_port: int = 587
    smtp_username: str | None = None
    smtp_password: str | None = None
    smtp_from_email: str | None = None

    @model_validator(mode="after")
    def validate_production_security(self):
        if self.app_env.lower() == "production":
            if self.jwt_secret_key == "development-only-change-this-secret" or len(self.jwt_secret_key) < 32:
                raise ValueError("Production requires a unique JWT_SECRET_KEY with at least 32 characters")
            if "*" in self.cors_origins:
                raise ValueError("Wildcard CORS origins are not allowed in production")
            if self.access_token_expire_minutes > 60 or self.access_token_expire_minutes < 5:
                raise ValueError("Production access token expiry must be between 5 and 60 minutes")
            if not self.database_url.startswith(("postgresql://", "postgresql+psycopg://")):
                raise ValueError("Production requires PostgreSQL via DATABASE_URL")
            if not self.cors_origins or any(not origin.startswith("https://") for origin in self.cors_origins):
                raise ValueError("Production CORS_ORIGINS must contain explicit HTTPS origins only")
            if not self.payment_finish_url.startswith("https://"):
                raise ValueError("Production PAYMENT_FINISH_URL must use HTTPS")
            if not self.bank_account_encryption_key:
                raise ValueError("Production requires BANK_ACCOUNT_ENCRYPTION_KEY")
            try:
                Fernet(self.bank_account_encryption_key.encode("ascii"))
            except (ValueError, UnicodeEncodeError) as exc:
                raise ValueError("BANK_ACCOUNT_ENCRYPTION_KEY must be a valid Fernet key") from exc
        return self

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()
