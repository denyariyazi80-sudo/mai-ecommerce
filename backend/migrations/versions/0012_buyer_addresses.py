"""Add buyer saved delivery addresses."""

from alembic import op
import sqlalchemy as sa

revision = "0012_buyer_addresses"
down_revision = "0011_account_and_seller_preferences"
branch_labels = None
depends_on = None


def upgrade() -> None:
    if "buyer_addresses" in set(sa.inspect(op.get_bind()).get_table_names()):
        return
    op.create_table(
        "buyer_addresses",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("recipient_name", sa.String(120), nullable=False),
        sa.Column("phone", sa.String(30), nullable=False),
        sa.Column("label", sa.String(40), nullable=False, server_default="Rumah"),
        sa.Column("province", sa.String(100), nullable=False),
        sa.Column("city", sa.String(100), nullable=False),
        sa.Column("district", sa.String(100), nullable=False),
        sa.Column("postal_code", sa.String(10), nullable=False),
        sa.Column("address_line", sa.String(500), nullable=False),
        sa.Column("notes", sa.String(300), nullable=False, server_default=""),
        sa.Column("is_default", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.current_timestamp()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.current_timestamp()),
    )
    op.create_index("ix_buyer_addresses_user_id", "buyer_addresses", ["user_id"])
    op.create_index("ix_buyer_addresses_user_default", "buyer_addresses", ["user_id", "is_default"])


def downgrade() -> None:
    op.drop_index("ix_buyer_addresses_user_default", table_name="buyer_addresses")
    op.drop_index("ix_buyer_addresses_user_id", table_name="buyer_addresses")
    op.drop_table("buyer_addresses")
