from types import SimpleNamespace

import pytest
from fastapi import Request
from sqlalchemy.engine import Engine

from app import db
from app.core.config import settings


def make_request(env=None):
    scope = {"type": "http", "method": "GET", "path": "/ready", "headers": [], "query_string": b""}
    if env is not None:
        scope["env"] = env
    return Request(scope)


def test_hyperdrive_binding_builds_pg8000_engine():
    binding = SimpleNamespace(
        host="hyperdrive.example",
        port="5432",
        user="ramein",
        password="not-a-real-secret",
        database="ramein",
    )
    engine = db.get_engine(make_request(SimpleNamespace(HYPERDRIVE=binding)))
    try:
        assert isinstance(engine, Engine)
        assert engine.url.drivername == "postgresql+pg8000"
        assert engine.url.host == "hyperdrive.example"
        assert engine.url.port == 5432
        assert engine.url.username == "ramein"
        assert engine.url.database == "ramein"
        assert engine.pool.__class__.__name__ == "NullPool"
    finally:
        engine.dispose()


def test_hyperdrive_missing_fields_fail_closed():
    binding = SimpleNamespace(host="hyperdrive.example", port="5432", user="ramein", password="", database="ramein")
    with pytest.raises(RuntimeError, match="missing required fields"):
        db.get_engine(make_request(SimpleNamespace(HYPERDRIVE=binding)))


def test_production_without_hyperdrive_fails_closed(monkeypatch):
    monkeypatch.setattr(settings, "app_env", "production")
    with pytest.raises(RuntimeError, match="HYPERDRIVE"):
        db.get_engine(make_request())


def test_local_environment_uses_configured_database(monkeypatch, tmp_path):
    database_file = tmp_path / "test.db"
    monkeypatch.setattr(settings, "app_env", "development")
    monkeypatch.setattr(settings, "database_url", f"sqlite:///{database_file}")
    engine = db.get_engine(make_request())
    try:
        assert engine.url.drivername == "sqlite"
        with engine.connect() as connection:
            assert connection.exec_driver_sql("SELECT 1").scalar_one() == 1
    finally:
        engine.dispose()


def test_cloudflare_native_r2_accepts_public_url_without_s3_credentials():
    from app.core.config import Settings

    configured = Settings(
        _env_file=None,
        cloudflare_workers=True,
        r2_public_base_url="https://media.example.com",
    )
    assert configured.r2_public_base_url == "https://media.example.com"


def test_cloudflare_native_r2_rejects_non_https_public_url():
    from app.core.config import Settings

    with pytest.raises(ValueError, match="R2_PUBLIC_BASE_URL must use HTTPS"):
        Settings(
            _env_file=None,
            cloudflare_workers=True,
            r2_public_base_url="http://media.example.com",
        )
