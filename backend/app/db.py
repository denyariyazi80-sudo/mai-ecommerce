from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from app.core.config import settings

is_sqlite = settings.database_url.startswith("sqlite")
connect_args = {"check_same_thread": False} if is_sqlite else {"connect_timeout": 5}
engine_options = {
    "connect_args": connect_args,
    "pool_pre_ping": True,
}

# Bound PostgreSQL connections so a burst of requests cannot exhaust the
# database connection limit. Recycle idle connections before common server
# and pooler idle timeouts; fail quickly when the pool is saturated.
if not is_sqlite:
    engine_options.update(
        pool_size=3,
        max_overflow=2,
        pool_timeout=10,
        pool_recycle=1800,
    )

engine = create_engine(settings.database_url, **engine_options)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


class Base(DeclarativeBase):
    pass


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
