"""Add refund workflow and accounting reversals.
Revision ID: 0017_refunds_and_ledger_reversals
Revises: 0016_marketplace_ledger
"""
from alembic import op
import sqlalchemy as sa

revision = "0017_refunds_and_ledger_reversals"
down_revision = "0016_marketplace_ledger"
branch_labels = None
depends_on = None

def upgrade() -> None:
    tables = set(sa.inspect(op.get_bind()).get_table_names())
    if "refund_requests" not in tables:
        op.create_table(
            "refund_requests",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("order_id", sa.Integer(), sa.ForeignKey("orders.id"), nullable=False),
            sa.Column("buyer_user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
            sa.Column("reason", sa.String(1000), nullable=False),
            sa.Column("status", sa.String(32), nullable=False, server_default="pending_review"),
            sa.Column("admin_note", sa.String(500), nullable=False, server_default=""),
            sa.Column("refund_reference", sa.String(120), nullable=False, server_default=""),
            sa.Column("reviewed_by_user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
            sa.UniqueConstraint("order_id", name="uq_refund_request_order"),
        )
        op.create_index("ix_refund_requests_id", "refund_requests", ["id"])
        op.create_index("ix_refund_requests_order_id", "refund_requests", ["order_id"])
        op.create_index("ix_refund_requests_buyer_user_id", "refund_requests", ["buyer_user_id"])
    if "marketplace_ledger_adjustments" not in tables:
        op.create_table(
            "marketplace_ledger_adjustments",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("ledger_entry_id", sa.Integer(), sa.ForeignKey("marketplace_ledger_entries.id"), nullable=False),
            sa.Column("refund_request_id", sa.Integer(), sa.ForeignKey("refund_requests.id"), nullable=False),
            sa.Column("order_id", sa.Integer(), sa.ForeignKey("orders.id"), nullable=False),
            sa.Column("seller_user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
            sa.Column("gross_reversal_idr", sa.Integer(), nullable=False),
            sa.Column("fee_reversal_idr", sa.Integer(), nullable=False),
            sa.Column("seller_net_reversal_idr", sa.Integer(), nullable=False),
            sa.Column("recovery_due_idr", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("idempotency_key", sa.String(140), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.UniqueConstraint("idempotency_key", name="uq_marketplace_adjustment_idempotency"),
        )
        for col in ("id", "ledger_entry_id", "refund_request_id", "order_id", "seller_user_id"):
            op.create_index(f"ix_marketplace_ledger_adjustments_{col}", "marketplace_ledger_adjustments", [col])
    if "recovery_due_balance_idr" not in {c["name"] for c in sa.inspect(op.get_bind()).get_columns("seller_wallet_accounts")}:
        op.add_column("seller_wallet_accounts", sa.Column("recovery_due_balance_idr", sa.Integer(), nullable=False, server_default="0"))
        op.create_check_constraint("ck_wallet_recovery_due_nonnegative", "seller_wallet_accounts", "recovery_due_balance_idr >= 0")

def downgrade() -> None:
    op.drop_constraint("ck_wallet_recovery_due_nonnegative", "seller_wallet_accounts", type_="check")
    op.drop_column("seller_wallet_accounts", "recovery_due_balance_idr")
    for col in ("seller_user_id", "order_id", "refund_request_id", "ledger_entry_id", "id"):
        op.drop_index(f"ix_marketplace_ledger_adjustments_{col}", table_name="marketplace_ledger_adjustments")
    op.drop_table("marketplace_ledger_adjustments")
    for col in ("buyer_user_id", "order_id", "id"):
        op.drop_index(f"ix_refund_requests_{col}", table_name="refund_requests")
    op.drop_table("refund_requests")
