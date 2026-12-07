"""Add buyer reward cashout requests."""
from alembic import op
import sqlalchemy as sa

revision = "0031_buyer_reward_cashouts"
down_revision = "0030_usernames"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if not inspector.has_table("buyer_reward_cashouts"):
        op.create_table(
            "buyer_reward_cashouts",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
            sa.Column("points_spent", sa.Integer(), nullable=False),
            sa.Column("gross_amount_idr", sa.Integer(), nullable=False),
            sa.Column("transfer_fee_idr", sa.Integer(), nullable=False),
            sa.Column("net_amount_idr", sa.Integer(), nullable=False),
            sa.Column("bank_name", sa.String(100), nullable=False),
            sa.Column("account_holder_name", sa.String(120), nullable=False),
            sa.Column("account_number_encrypted", sa.String(1000), nullable=False),
            sa.Column("account_number_last4", sa.String(4), nullable=False),
            sa.Column("status", sa.String(24), nullable=False, server_default="pending"),
            sa.Column("admin_note", sa.String(500), nullable=False, server_default=""),
            sa.Column("transfer_reference", sa.String(120), nullable=False, server_default=""),
            sa.Column("reviewed_by_user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        )
    inspector = sa.inspect(bind)
    if inspector.has_table("buyer_reward_cashouts"):
        indexes = {item["name"] for item in inspector.get_indexes("buyer_reward_cashouts")}
        if "ix_buyer_reward_cashouts_user_id" not in indexes:
            op.create_index("ix_buyer_reward_cashouts_user_id", "buyer_reward_cashouts", ["user_id"])


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if inspector.has_table("buyer_reward_cashouts"):
        indexes = {item["name"] for item in inspector.get_indexes("buyer_reward_cashouts")}
        if "ix_buyer_reward_cashouts_user_id" in indexes:
            op.drop_index("ix_buyer_reward_cashouts_user_id", table_name="buyer_reward_cashouts")
        op.drop_table("buyer_reward_cashouts")
