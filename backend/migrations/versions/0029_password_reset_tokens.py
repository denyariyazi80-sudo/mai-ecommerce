"""Add password reset tokens.

The initial baseline migration creates the complete ORM metadata. On a fresh
install this table can therefore already exist when this revision is reached.
Keep the revision safe for both baseline-created and incremental databases.
"""
from alembic import op
import sqlalchemy as sa

revision = "0029_password_reset_tokens"
down_revision = "0028_ad_campaigns"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if not inspector.has_table("password_reset_tokens"):
        op.create_table(
            "password_reset_tokens",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("user_id", sa.Integer(), nullable=False, index=True),
            sa.Column("token_hash", sa.String(length=64), nullable=False, unique=True, index=True),
            sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )


def downgrade() -> None:
    if sa.inspect(op.get_bind()).has_table("password_reset_tokens"):
        op.drop_table("password_reset_tokens")
