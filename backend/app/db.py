import asyncio

from fastapi import Request
from sqlalchemy import create_engine
from sqlalchemy.engine import Engine, URL
from sqlalchemy.orm import DeclarativeBase, sessionmaker
from sqlalchemy.pool import NullPool

from app.core.config import settings


class Base(DeclarativeBase):
    pass


# Cloudflare Python Workers can process requests concurrently while synchronous
# database drivers perform asynchronous socket I/O underneath. Serialize all
# request-scoped SQLAlchemy work within this isolate.
hyperdrive_db_lock = asyncio.Lock()


def _hyperdrive_engine(binding) -> Engine:
    """Create a request-scoped SQLAlchemy engine backed by Cloudflare Hyperdrive."""
    required = ("host", "port", "user", "password", "database")
    missing = [name for name in required if not getattr(binding, name, None)]
    if missing:
        raise RuntimeError(f"Hyperdrive binding is missing required fields: {', '.join(missing)}")

    url = URL.create(
        drivername="postgresql+pg8000",
        username=binding.user,
        password=binding.password,
        host=binding.host,
        port=int(binding.port),
        database=binding.database,
    )
    # Hyperdrive terminates TLS before forwarding traffic to the database.
    # Disable pg8000's client-side TLS for this Worker-to-Hyperdrive socket.
    # NullPool delegates connection pooling to Hyperdrive and avoids retaining
    # sockets across requests in the isolate.
    return create_engine(
        url,
        connect_args={"ssl_context": False},
        poolclass=NullPool,
        pool_pre_ping=True,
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
                engine.dispose()
        return

    engine = get_engine(request)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
        engine.dispose()
