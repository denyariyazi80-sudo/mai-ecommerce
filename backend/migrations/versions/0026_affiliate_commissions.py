"""Add affiliate order attribution and commission records."""
from alembic import op
import sqlalchemy as sa

revision = "0026_affiliate_commissions"
down_revision = "0025_product_image_url"
branch_labels = None
depends_on = None


def upgrade():
    # The test app imports all ORM models and may create_all() before Alembic runs.
    # Skip creation when that bootstrap has already created the table.
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if not inspector.has_table("affiliate_commissions"):
        op.create_table(
            "affiliate_commissions",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("order_id", sa.Integer(), sa.ForeignKey("orders.id"), nullable=False),
            sa.Column("affiliate_user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
            sa.Column("affiliate_link_id", sa.Integer(), sa.ForeignKey("affiliate_product_links.id"), nullable=False),
            sa.Column("product_id", sa.Integer(), sa.ForeignKey("products.id"), nullable=False),
            sa.Column("eligible_sales_idr", sa.Integer(), nullable=False),
            sa.Column("commission_rate_bps", sa.Integer(), nullable=False),
            sa.Column("commission_amount_idr", sa.Integer(), nullable=False),
            sa.Column("status", sa.String(length=24), nullable=False, server_default="pending_payment"),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.UniqueConstraint("order_id", name="uq_affiliate_commission_order"),
        )
        op.create_index("ix_affiliate_commissions_order_id", "affiliate_commissions", ["order_id"])
        op.create_index("ix_affiliate_commissions_affiliate_user_id", "affiliate_commissions", ["affiliate_user_id"])


def downgrade():
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if inspector.has_table("affiliate_commissions"):
        op.drop_table("affiliate_commissions")
