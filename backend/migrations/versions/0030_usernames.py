"""Add unique usernames and backfill existing user accounts."""
from alembic import op
import sqlalchemy as sa
import re

revision = "0030_usernames"
down_revision = "0029_password_reset_tokens"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("users", sa.Column("username", sa.String(length=32), nullable=True))
    bind = op.get_bind()
    rows = bind.execute(sa.text("SELECT id, email FROM users ORDER BY id")).mappings().all()
    used = set()
    for row in rows:
        local = row["email"].split("@", 1)[0].lower()
        base = re.sub(r"[^a-z0-9_]", "_", local).strip("_") or "user"
        base = base[:23]
        candidate = base
        if candidate in used or len(candidate) < 4:
            candidate = f"{base[:23]}_{row['id']}"
        while candidate in used:
            candidate = f"user_{row['id']}_{len(used)}"
        used.add(candidate)
        bind.execute(sa.text("UPDATE users SET username = :username WHERE id = :id"),
                     {"username": candidate, "id": row["id"]})
    op.alter_column("users", "username", nullable=False)
    op.create_index("ix_users_username", "users", ["username"], unique=True)


def downgrade() -> None:
    op.drop_index("ix_users_username", table_name="users")
    op.drop_column("users", "username")
