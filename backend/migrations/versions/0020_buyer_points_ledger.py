"""Add idempotent buyer reward points ledger.

Revision ID: 0020_buyer_points_ledger
Revises: 0019_affiliate_creator_center
"""
from alembic import op
import sqlalchemy as sa

revision = "0020_buyer_points_ledger"
down_revision = "0019_affiliate_creator_center"
branch_labels = None
depends_on = None


def upgrade() -> None:
    if "buyer_point_ledger" not in sa.inspect(op.get_bind()).get_table_names():
        op.create_table(
            "buyer_point_ledger",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
            sa.Column("points", sa.Integer(), nullable=False),
            sa.Column("entry_type", sa.String(24), nullable=False),
            sa.Column("source_type", sa.String(32), nullable=False),
            sa.Column("source_id", sa.String(80), nullable=False),
            sa.Column("description", sa.String(240), nullable=False, server_default=""),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.UniqueConstraint("user_id", "source_type", "source_id", "entry_type", name="uq_buyer_point_source"),
            sa.CheckConstraint("points != 0", name="ck_buyer_point_nonzero"),
        )
        op.create_index("ix_buyer_point_ledger_user_id", "buyer_point_ledger", ["user_id"])


def downgrade() -> None:
    if "buyer_point_ledger" in sa.inspect(op.get_bind()).get_table_names():
        op.drop_table("buyer_point_ledger")
