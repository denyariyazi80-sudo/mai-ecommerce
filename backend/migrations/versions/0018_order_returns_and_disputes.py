"""Add buyer return and dispute case management.
Revision ID: 0018_order_returns_and_disputes
Revises: 0017_refunds_and_ledger_reversals
"""
from alembic import op
import sqlalchemy as sa

revision = "0018_order_returns_and_disputes"
down_revision = "0017_refunds_and_ledger_reversals"
branch_labels = None
depends_on = None

def upgrade() -> None:
    tables = set(sa.inspect(op.get_bind()).get_table_names())
    if "order_cases" not in tables:
        op.create_table(
            "order_cases",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("order_id", sa.Integer(), sa.ForeignKey("orders.id"), nullable=False),
            sa.Column("buyer_user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
            sa.Column("case_type", sa.String(20), nullable=False),
            sa.Column("reason", sa.String(1200), nullable=False),
            sa.Column("evidence_url", sa.String(1000), nullable=False, server_default=""),
            sa.Column("status", sa.String(32), nullable=False, server_default="open"),
            sa.Column("seller_response", sa.String(1200), nullable=False, server_default=""),
            sa.Column("admin_note", sa.String(1000), nullable=False, server_default=""),
            sa.Column("resolved_by_user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
            sa.UniqueConstraint("order_id", name="uq_order_case_order"),
        )
        for col in ("id", "order_id", "buyer_user_id"):
            op.create_index(f"ix_order_cases_{col}", "order_cases", [col])

def downgrade() -> None:
    for col in ("buyer_user_id", "order_id", "id"):
        op.drop_index(f"ix_order_cases_{col}", table_name="order_cases")
    op.drop_table("order_cases")
