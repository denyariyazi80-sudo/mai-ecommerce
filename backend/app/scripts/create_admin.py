import os
import sys

from sqlalchemy import select

from app.db import SessionLocal
from app.models import User
from app.security import hash_password


def main() -> int:
    email = os.getenv("ADMIN_EMAIL", "").strip().lower()
    full_name = os.getenv("ADMIN_NAME", "").strip()
    password = os.getenv("ADMIN_PASSWORD", "")

    if not email or not full_name or len(password) < 16:
        print("Set ADMIN_EMAIL, ADMIN_NAME, and ADMIN_PASSWORD (minimum 16 characters).", file=sys.stderr)
        return 2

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

        admin = User(
            email=email,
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


if __name__ == "__main__":
    raise SystemExit(main())
