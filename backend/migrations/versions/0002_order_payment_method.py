"""Add payment method selection to marketplace orders."""
from alembic import op
import sqlalchemy as sa

revision = "0002_order_payment_method"
down_revision = "0001_initial_schema"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # The initial baseline creates the current ORM metadata on a fresh DB.
    # Keep this revision compatible with both that schema and older databases.
    columns = {column["name"] for column in sa.inspect(op.get_bind()).get_columns("orders")}
    if "payment_method" not in columns:
        op.add_column(
            "orders",
            sa.Column("payment_method", sa.String(length=30), nullable=False, server_default="bank_transfer"),
        )


def downgrade() -> None:
    columns = {column["name"] for column in sa.inspect(op.get_bind()).get_columns("orders")}
    if "payment_method" in columns:
        op.drop_column("orders", "payment_method")
