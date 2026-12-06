"""Add shipment tracking fields to seller orders."""
from alembic import op
import sqlalchemy as sa

revision = "0003_seller_shipment_tracking"
down_revision = "0002_order_payment_method"
branch_labels = None
depends_on = None


def upgrade() -> None:
    columns = {column["name"] for column in sa.inspect(op.get_bind()).get_columns("seller_orders")}
    if "courier_name" not in columns:
        op.add_column("seller_orders", sa.Column("courier_name", sa.String(length=80), nullable=True))
    if "tracking_number" not in columns:
        op.add_column("seller_orders", sa.Column("tracking_number", sa.String(length=100), nullable=True))
    if "shipped_at" not in columns:
        op.add_column("seller_orders", sa.Column("shipped_at", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    columns = {column["name"] for column in sa.inspect(op.get_bind()).get_columns("seller_orders")}
    for name in ("shipped_at", "tracking_number", "courier_name"):
        if name in columns:
            op.drop_column("seller_orders", name)
