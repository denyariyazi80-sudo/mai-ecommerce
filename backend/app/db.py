import asyncio
from functools import lru_cache

from fastapi import Request
from sqlalchemy import create_engine
from sqlalchemy.engine import Engine, URL
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from app.core.config import settings


class Base(DeclarativeBase):
    pass


# Serialize synchronous ORM work within this Worker isolate.
hyperdrive_db_lock = asyncio.Lock()


@lru_cache(maxsize=2)
def _cached_hyperdrive_engine(host: str, port: int, user: str, password: str, database: str) -> Engine:
    """Reuse one bounded SQLAlchemy pool per Hyperdrive binding."""
    url = URL.create(
        drivername="postgresql+pg8000",
        username=user,
        password=password,
        host=host,
        port=port,
        database=database,
    )
    # Reuse the Worker-to-Hyperdrive connection. Hyperdrive pools upstream;
    # one local connection avoids rebuilding engine/driver state per request.
    return create_engine(
        url,
        connect_args={"ssl_context": False},
        pool_size=1,
        max_overflow=0,
        pool_pre_ping=False,
        pool_recycle=300,
        pool_timeout=10,
    )


def _hyperdrive_engine(binding) -> Engine:
    required = ("host", "port", "user", "password", "database")
    missing = [name for name in required if not getattr(binding, name, None)]
    if missing:
        raise RuntimeError(f"Hyperdrive binding is missing required fields: {', '.join(missing)}")
    return _cached_hyperdrive_engine(
        str(binding.host),
        int(binding.port),
        str(binding.user),
        str(binding.password),
        str(binding.database),
    )


def get_engine(request: Request) -> Engine:
    env = request.scope.get("env")
    hyperdrive = getattr(env, "HYPERDRIVE", None) if env is not None else None
    if hyperdrive is not None:
        return _hyperdrive_engine(hyperdrive)

    if settings.app_env.lower() == "production":
        raise RuntimeError("Production database binding HYPERDRIVE is not available")

    connect_args = {"check_same_thread": False} if settings.database_url.startswith("sqlite") else {}
    return create_engine(settings.database_url, connect_args=connect_args, pool_pre_ping=True)


async def get_db(request: Request):
    env = request.scope.get("env")
    hyperdrive = getattr(env, "HYPERDRIVE", None) if env is not None else None

    if hyperdrive is not None:
        async with hyperdrive_db_lock:
            engine = get_engine(request)
            SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
            db = SessionLocal()
            try:
                yield db
            finally:
                db.close()
        return

    engine = get_engine(request)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
        engine.dispose()
