"""Add encrypted seller payout bank account storage."""

from alembic import op
import sqlalchemy as sa

revision = "0009_seller_payout_bank_accounts"
down_revision = "0008_marketplace_fee_policy"
branch_labels = None
depends_on = None


def upgrade() -> None:
    if "seller_payout_bank_accounts" not in set(sa.inspect(op.get_bind()).get_table_names()):
        op.create_table(
            "seller_payout_bank_accounts",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
            sa.Column("bank_code", sa.String(length=20), nullable=False),
            sa.Column("bank_name", sa.String(length=80), nullable=False),
            sa.Column("account_holder_name", sa.String(length=120), nullable=False),
            sa.Column("account_number_encrypted", sa.String(length=500), nullable=False),
            sa.Column("account_number_last4", sa.String(length=4), nullable=False),
            sa.Column("verification_status", sa.String(length=20), nullable=False, server_default="pending_review"),
            sa.Column("verification_note", sa.String(length=500), nullable=True),
            sa.Column("reviewed_by_user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.current_timestamp()),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.current_timestamp()),
            sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
            sa.UniqueConstraint("user_id", name="uq_seller_payout_bank_user"),
            sa.CheckConstraint(
                "verification_status IN ('pending_review', 'verified', 'rejected')",
                name="ck_seller_payout_bank_status",
            ),
        )
        op.create_index(
            "ix_seller_payout_bank_accounts_user_id",
            "seller_payout_bank_accounts",
            ["user_id"],
        )


def downgrade() -> None:
    if "seller_payout_bank_accounts" in set(sa.inspect(op.get_bind()).get_table_names()):
        op.drop_index("ix_seller_payout_bank_accounts_user_id", table_name="seller_payout_bank_accounts")
        op.drop_table("seller_payout_bank_accounts")
