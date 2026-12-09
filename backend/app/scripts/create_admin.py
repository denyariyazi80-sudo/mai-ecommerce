import os
import re
import sys

from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app.models import User
from app.security import hash_password


def main() -> int:
    email = os.getenv("ADMIN_EMAIL", "").strip().lower()
    full_name = os.getenv("ADMIN_NAME", "").strip()
    password = os.getenv("ADMIN_PASSWORD", "")
    database_url = os.getenv("DATABASE_URL", "").strip()

    if not email or not full_name or len(password) < 16:
        print("Set ADMIN_EMAIL, ADMIN_NAME, and ADMIN_PASSWORD (minimum 16 characters).", file=sys.stderr)
        return 2
    if not database_url.startswith(("postgresql://", "postgresql+pg8000://", "postgresql+psycopg://")):
        print("Set DATABASE_URL to the production PostgreSQL connection URI.", file=sys.stderr)
        return 2

    engine = create_engine(database_url, pool_pre_ping=True)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    db = SessionLocal()
    try:
        existing_admin = db.scalar(select(User).where(User.role == "admin"))
        if existing_admin:
            print("An administrator already exists. Bootstrap is disabled.", file=sys.stderr)
            return 3

        existing_user = db.scalar(select(User).where(User.email == email))
        if existing_user:
            print("This email already belongs to an account; refusing role escalation.", file=sys.stderr)
            return 4

        # username is NOT NULL and unique in the production users table.
        base_username = re.sub(r"[^a-z0-9_]", "", email.split("@", 1)[0])[:24]
        if len(base_username) < 4:
            base_username = "adminuser"
        username = base_username
        suffix = 1
        while db.scalar(select(User.id).where(User.username == username)):
            username = f"{base_username[:27]}{suffix}"
            suffix += 1

        admin = User(
            email=email,
            username=username,
            full_name=full_name,
            password_hash=hash_password(password),
            role="admin",
            status="active",
        )
        db.add(admin)
        db.commit()
        print(f"Initial administrator created: {email}")
        return 0
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
        engine.dispose()


if __name__ == "__main__":
    raise SystemExit(main())
