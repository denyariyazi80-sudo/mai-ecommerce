"""Add seller wallet ledger and payout requests."""

from alembic import op
import sqlalchemy as sa

revision = "0010_seller_wallet_and_payouts"
down_revision = "0009_seller_payout_bank_accounts"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    tables = set(sa.inspect(bind).get_table_names())

    if "seller_wallet_accounts" not in tables:
        op.create_table(
            "seller_wallet_accounts",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
            sa.Column("available_balance_idr", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("pending_balance_idr", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("reserved_balance_idr", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.current_timestamp()),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.current_timestamp()),
            sa.UniqueConstraint("user_id", name="uq_seller_wallet_user"),
            sa.CheckConstraint("available_balance_idr >= 0", name="ck_wallet_available_nonnegative"),
            sa.CheckConstraint("pending_balance_idr >= 0", name="ck_wallet_pending_nonnegative"),
            sa.CheckConstraint("reserved_balance_idr >= 0", name="ck_wallet_reserved_nonnegative"),
        )
        op.create_index("ix_seller_wallet_accounts_user_id", "seller_wallet_accounts", ["user_id"])

    if "seller_wallet_ledger" not in tables:
        op.create_table(
            "seller_wallet_ledger",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("wallet_account_id", sa.Integer(), sa.ForeignKey("seller_wallet_accounts.id"), nullable=False),
            sa.Column("seller_user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
            sa.Column("entry_type", sa.String(length=30), nullable=False),
            sa.Column("balance_bucket", sa.String(length=20), nullable=False),
            sa.Column("amount_idr", sa.Integer(), nullable=False),
            sa.Column("source_type", sa.String(length=40), nullable=False),
            sa.Column("source_id", sa.String(length=100), nullable=False),
            sa.Column("idempotency_key", sa.String(length=140), nullable=False),
            sa.Column("description", sa.String(length=500), nullable=False, server_default=""),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.current_timestamp()),
            sa.UniqueConstraint("idempotency_key", name="uq_wallet_ledger_idempotency_key"),
            sa.CheckConstraint("amount_idr != 0", name="ck_wallet_ledger_nonzero_amount"),
            sa.CheckConstraint("balance_bucket IN ('available', 'pending', 'reserved')", name="ck_wallet_ledger_bucket"),
            sa.CheckConstraint(
                "entry_type IN ('sale_pending', 'sale_available', 'payout_hold', 'payout_release', 'marketplace_fee', 'refund', 'adjustment')",
                name="ck_wallet_ledger_entry_type",
            ),
        )
        op.create_index("ix_seller_wallet_ledger_wallet_account_id", "seller_wallet_ledger", ["wallet_account_id"])
        op.create_index("ix_seller_wallet_ledger_seller_user_id", "seller_wallet_ledger", ["seller_user_id"])

    if "seller_payout_requests" not in tables:
        op.create_table(
            "seller_payout_requests",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("seller_user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
            sa.Column("bank_account_id", sa.Integer(), sa.ForeignKey("seller_payout_bank_accounts.id"), nullable=False),
            sa.Column("amount_idr", sa.Integer(), nullable=False),
            sa.Column("status", sa.String(length=30), nullable=False, server_default="pending_review"),
            sa.Column("idempotency_key", sa.String(length=140), nullable=False),
            sa.Column("seller_note", sa.String(length=500), nullable=True),
            sa.Column("admin_note", sa.String(length=500), nullable=True),
            sa.Column("reviewed_by_user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.current_timestamp()),
            sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
            sa.UniqueConstraint("idempotency_key", name="uq_seller_payout_idempotency_key"),
            sa.CheckConstraint("amount_idr >= 25000", name="ck_payout_minimum_amount"),
            sa.CheckConstraint("status IN ('pending_review', 'approved_pending_provider', 'rejected')", name="ck_payout_request_status"),
        )
        op.create_index("ix_seller_payout_requests_seller_user_id", "seller_payout_requests", ["seller_user_id"])


def downgrade() -> None:
    bind = op.get_bind()
    tables = set(sa.inspect(bind).get_table_names())
    if "seller_payout_requests" in tables:
        op.drop_index("ix_seller_payout_requests_seller_user_id", table_name="seller_payout_requests")
        op.drop_table("seller_payout_requests")
    if "seller_wallet_ledger" in tables:
        op.drop_index("ix_seller_wallet_ledger_seller_user_id", table_name="seller_wallet_ledger")
        op.drop_index("ix_seller_wallet_ledger_wallet_account_id", table_name="seller_wallet_ledger")
        op.drop_table("seller_wallet_ledger")
    if "seller_wallet_accounts" in tables:
        op.drop_index("ix_seller_wallet_accounts_user_id", table_name="seller_wallet_accounts")
        op.drop_table("seller_wallet_accounts")
