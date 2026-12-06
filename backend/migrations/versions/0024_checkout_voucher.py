"""Persist voucher discounts on orders."""
from alembic import op
import sqlalchemy as sa

revision = "0024_checkout_voucher"
down_revision = "0023_buyer_game_campaigns"
branch_labels = None
depends_on = None

def upgrade():
    inspector = sa.inspect(op.get_bind())
    if "orders" not in inspector.get_table_names():
        return
    columns = {item["name"] for item in inspector.get_columns("orders")}
    if "subtotal_amount_idr" not in columns:
        op.add_column("orders", sa.Column("subtotal_amount_idr", sa.Integer(), nullable=False, server_default="0"))
    if "discount_amount_idr" not in columns:
        op.add_column("orders", sa.Column("discount_amount_idr", sa.Integer(), nullable=False, server_default="0"))
    if "voucher_redemption_id" not in columns:
        op.add_column("orders", sa.Column("voucher_redemption_id", sa.Integer(), nullable=True))

def downgrade():
    inspector = sa.inspect(op.get_bind())
    if "orders" not in inspector.get_table_names():
        return
    columns = {item["name"] for item in inspector.get_columns("orders")}
    for name in ("voucher_redemption_id", "discount_amount_idr", "subtotal_amount_idr"):
        if name in columns:
            op.drop_column("orders", name)
