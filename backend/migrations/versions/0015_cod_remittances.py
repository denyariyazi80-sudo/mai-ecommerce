"""Add COD courier remittance reporting and review.

Revision ID: 0015_cod_remittances
Revises: 0014_bank_transfer_submissions
"""
from alembic import op
import sqlalchemy as sa

revision = "0015_cod_remittances"
down_revision = "0014_bank_transfer_submissions"
branch_labels = None
depends_on = None


def upgrade() -> None:
    if "cod_remittances" in set(sa.inspect(op.get_bind()).get_table_names()):
        return
    op.create_table(
        "cod_remittances",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("seller_order_id", sa.Integer(), nullable=False),
        sa.Column("order_id", sa.Integer(), nullable=False),
        sa.Column("store_id", sa.Integer(), nullable=False),
        sa.Column("seller_user_id", sa.Integer(), nullable=False),
        sa.Column("amount_idr", sa.Integer(), nullable=False),
        sa.Column("courier_name", sa.String(length=80), nullable=False),
        sa.Column("courier_reference", sa.String(length=120), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False, server_default="pending_review"),
        sa.Column("reviewed_by_user_id", sa.Integer(), nullable=True),
        sa.Column("review_note", sa.String(length=500), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
    )
    for column in ("id", "seller_order_id", "order_id", "store_id", "seller_user_id"):
        op.create_index(f"ix_cod_remittances_{column}", "cod_remittances", [column])


def downgrade() -> None:
    for column in ("seller_user_id", "store_id", "order_id", "seller_order_id", "id"):
        op.drop_index(f"ix_cod_remittances_{column}", table_name="cod_remittances")
    op.drop_table("cod_remittances")
