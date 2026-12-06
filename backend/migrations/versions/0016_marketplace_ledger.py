"""Add marketplace accounting ledger.

Revision ID: 0016_marketplace_ledger
Revises: 0015_cod_remittances
"""
from alembic import op
import sqlalchemy as sa

revision = "0016_marketplace_ledger"
down_revision = "0015_cod_remittances"
branch_labels = None
depends_on = None


def upgrade() -> None:
    if "marketplace_ledger_entries" in set(sa.inspect(op.get_bind()).get_table_names()):
        return
    op.create_table(
        "marketplace_ledger_entries",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("order_id", sa.Integer(), sa.ForeignKey("orders.id"), nullable=False),
        sa.Column("seller_order_id", sa.Integer(), sa.ForeignKey("seller_orders.id"), nullable=False),
        sa.Column("seller_user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("payment_method", sa.String(length=30), nullable=False),
        sa.Column("gross_amount_idr", sa.Integer(), nullable=False),
        sa.Column("marketplace_fee_idr", sa.Integer(), nullable=False),
        sa.Column("seller_net_idr", sa.Integer(), nullable=False),
        sa.Column("settlement_status", sa.String(length=24), nullable=False, server_default="held"),
        sa.Column("idempotency_key", sa.String(length=140), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("released_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("idempotency_key", name="uq_marketplace_ledger_idempotency"),
    )
    for column in ("id", "order_id", "seller_order_id", "seller_user_id"):
        op.create_index(f"ix_marketplace_ledger_entries_{column}", "marketplace_ledger_entries", [column])


def downgrade() -> None:
    for column in ("seller_user_id", "seller_order_id", "order_id", "id"):
        op.drop_index(f"ix_marketplace_ledger_entries_{column}", table_name="marketplace_ledger_entries")
    op.drop_table("marketplace_ledger_entries")
