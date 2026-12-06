"""Add affiliate creator profiles and product links.
Revision ID: 0019_affiliate_creator_center
Revises: 0018_order_returns_and_disputes
"""
from alembic import op
import sqlalchemy as sa
revision = "0019_affiliate_creator_center"
down_revision = "0018_order_returns_and_disputes"
branch_labels = None
depends_on = None

def upgrade() -> None:
    tables = set(sa.inspect(op.get_bind()).get_table_names())
    if "affiliate_profiles" not in tables:
        op.create_table(
            "affiliate_profiles",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False, unique=True),
            sa.Column("status", sa.String(24), nullable=False, server_default="pending_review"),
            sa.Column("display_name", sa.String(120), nullable=False, server_default=""),
            sa.Column("channel_url", sa.String(500), nullable=False, server_default=""),
            sa.Column("commission_rate_bps", sa.Integer(), nullable=False, server_default="500"),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_affiliate_profiles_user_id", "affiliate_profiles", ["user_id"])
    if "affiliate_product_links" not in tables:
        op.create_table(
            "affiliate_product_links",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("affiliate_user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
            sa.Column("product_id", sa.Integer(), sa.ForeignKey("products.id"), nullable=False),
            sa.Column("code", sa.String(32), nullable=False, unique=True),
            sa.Column("click_count", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.UniqueConstraint("affiliate_user_id", "product_id", name="uq_affiliate_product_link_owner_product"),
        )
        op.create_index("ix_affiliate_product_links_affiliate_user_id", "affiliate_product_links", ["affiliate_user_id"])
        op.create_index("ix_affiliate_product_links_product_id", "affiliate_product_links", ["product_id"])

def downgrade() -> None:
    op.drop_table("affiliate_product_links")
    op.drop_table("affiliate_profiles")
