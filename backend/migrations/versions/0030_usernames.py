"""Add unique usernames and backfill existing user accounts.

The migration is safe to retry if SQLite committed the initial ADD COLUMN before
a later DDL operation failed. SQLite requires Alembic batch mode to change
the column's nullability.
"""
import re

import sqlalchemy as sa
from alembic import op

revision = "0030_usernames"
down_revision = "0029_password_reset_tokens"
branch_labels = None
depends_on = None


def _username_for(email: str, user_id: int, used: set[str]) -> str:
    local = (email or "").split("@", 1)[0].lower()
    base = re.sub(r"[^a-z0-9_]", "_", local).strip("_") or "user"
    base = base[:23]
    candidate = base
    if len(candidate) < 4 or candidate in used:
        candidate = f"{base[:23]}_{user_id}"
    suffix = 1
    while candidate in used:
        tail = f"_{user_id}_{suffix}"
        candidate = f"{base[: max(1, 32 - len(tail))]}{tail}"
        suffix += 1
    return candidate[:32]


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    columns = {column["name"] for column in inspector.get_columns("users")}

    # A previous SQLite attempt may have added this column before failing.
    if "username" not in columns:
        op.add_column(
            "users",
            sa.Column("username", sa.String(length=32), nullable=True),
        )

    rows = bind.execute(
        sa.text("SELECT id, email, username FROM users ORDER BY id")
    ).mappings().all()

    # Keep any username already populated by a previous partial run.
    used = {
        row["username"].strip().lower()
        for row in rows
        if row["username"] and row["username"].strip()
    }

    for row in rows:
        current = row["username"]
        if current and current.strip():
            continue
        candidate = _username_for(row["email"], row["id"], used)
        used.add(candidate.lower())
        bind.execute(
            sa.text("UPDATE users SET username = :username WHERE id = :id"),
            {"username": candidate, "id": row["id"]},
        )

    # SQLite cannot execute ALTER COLUMN ... SET NOT NULL. Batch mode
    # recreates the table while preserving existing rows and constraints.
    with op.batch_alter_table("users", recreate="auto") as batch_op:
        batch_op.alter_column(
            "username",
            existing_type=sa.String(length=32),
            nullable=False,
        )

    indexes = {index["name"] for index in sa.inspect(bind).get_indexes("users")}
    if "ix_users_username" not in indexes:
        op.create_index(
            "ix_users_username",
            "users",
            ["username"],
            unique=True,
        )


def downgrade() -> None:
    bind = op.get_bind()
    indexes = {index["name"] for index in sa.inspect(bind).get_indexes("users")}
    if "ix_users_username" in indexes:
        op.drop_index("ix_users_username", table_name="users")
    columns = {column["name"] for column in sa.inspect(bind).get_columns("users")}
    if "username" in columns:
        with op.batch_alter_table("users", recreate="auto") as batch_op:
            batch_op.drop_column("username")
