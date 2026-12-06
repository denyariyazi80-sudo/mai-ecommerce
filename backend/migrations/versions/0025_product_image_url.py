"""Add optional product image URL."""
from alembic import op
import sqlalchemy as sa

revision = "0025_product_image_url"
down_revision = "0024_checkout_voucher"
branch_labels = None
depends_on = None


def upgrade():
    inspector = sa.inspect(op.get_bind())
    if "products" not in inspector.get_table_names():
        return
    columns = {item["name"] for item in inspector.get_columns("products")}
    if "image_url" not in columns:
        op.add_column("products", sa.Column("image_url", sa.String(length=1000), nullable=True))


def downgrade():
    inspector = sa.inspect(op.get_bind())
    if "products" not in inspector.get_table_names():
        return
    columns = {item["name"] for item in inspector.get_columns("products")}
    if "image_url" in columns:
        op.drop_column("products", "image_url")
