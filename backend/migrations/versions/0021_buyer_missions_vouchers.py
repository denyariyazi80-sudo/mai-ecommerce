"""Add buyer missions and voucher redemption.

Revision ID: 0021_buyer_missions_vouchers
Revises: 0020_buyer_points_ledger
"""
from alembic import op
import sqlalchemy as sa

revision = "0021_buyer_missions_vouchers"
down_revision = "0020_buyer_points_ledger"
branch_labels = None
depends_on = None


def upgrade() -> None:
    tables = set(sa.inspect(op.get_bind()).get_table_names())
    if "buyer_missions" not in tables:
        op.create_table(
            "buyer_missions",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("title", sa.String(120), nullable=False),
            sa.Column("description", sa.String(500), nullable=False, server_default=""),
            sa.Column("mission_type", sa.String(32), nullable=False),
            sa.Column("reward_points", sa.Integer(), nullable=False),
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.CheckConstraint("reward_points > 0", name="ck_buyer_mission_reward_positive"),
        )
    if "buyer_vouchers" not in tables:
        op.create_table(
            "buyer_vouchers",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("code", sa.String(40), nullable=False, unique=True),
            sa.Column("title", sa.String(120), nullable=False),
            sa.Column("description", sa.String(500), nullable=False, server_default=""),
            sa.Column("points_cost", sa.Integer(), nullable=False),
            sa.Column("discount_type", sa.String(16), nullable=False, server_default="fixed"),
            sa.Column("discount_value", sa.Integer(), nullable=False),
            sa.Column("min_spend_idr", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("stock_quantity", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.CheckConstraint("points_cost > 0", name="ck_buyer_voucher_points_positive"),
            sa.CheckConstraint("discount_value > 0", name="ck_buyer_voucher_discount_positive"),
            sa.CheckConstraint("stock_quantity >= 0", name="ck_buyer_voucher_stock_nonnegative"),
        )
        op.create_index("ix_buyer_vouchers_code", "buyer_vouchers", ["code"])
    if "buyer_voucher_redemptions" not in tables:
        op.create_table(
            "buyer_voucher_redemptions",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
            sa.Column("voucher_id", sa.Integer(), sa.ForeignKey("buyer_vouchers.id"), nullable=False),
            sa.Column("redemption_code", sa.String(40), nullable=False, unique=True),
            sa.Column("points_spent", sa.Integer(), nullable=False),
            sa.Column("status", sa.String(20), nullable=False, server_default="issued"),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.UniqueConstraint("user_id", "voucher_id", name="uq_buyer_voucher_user"),
        )
        op.create_index("ix_buyer_voucher_redemptions_user_id", "buyer_voucher_redemptions", ["user_id"])
        op.create_index("ix_buyer_voucher_redemptions_voucher_id", "buyer_voucher_redemptions", ["voucher_id"])


def downgrade() -> None:
    tables = set(sa.inspect(op.get_bind()).get_table_names())
    if "buyer_voucher_redemptions" in tables:
        op.drop_table("buyer_voucher_redemptions")
    if "buyer_vouchers" in tables:
        op.drop_table("buyer_vouchers")
    if "buyer_missions" in tables:
        op.drop_table("buyer_missions")
