"""Add manual bank transfer submission review.

Revision ID: 0014_bank_transfer_submissions
Revises: 0013_order_status_history
"""
from alembic import op
import sqlalchemy as sa

revision = "0014_bank_transfer_submissions"
down_revision = "0013_order_status_history"
branch_labels = None
depends_on = None


def upgrade() -> None:
    if "bank_transfer_submissions" in set(sa.inspect(op.get_bind()).get_table_names()):
        return
    op.create_table(
        "bank_transfer_submissions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("order_id", sa.Integer(), nullable=False),
        sa.Column("buyer_user_id", sa.Integer(), nullable=False),
        sa.Column("amount_idr", sa.Integer(), nullable=False),
        sa.Column("payer_name", sa.String(length=120), nullable=False),
        sa.Column("transfer_reference", sa.String(length=80), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False, server_default="pending_review"),
        sa.Column("reviewed_by_user_id", sa.Integer(), nullable=True),
        sa.Column("review_note", sa.String(length=500), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("order_id", name="uq_bank_transfer_submission_order"),
    )
    op.create_index("ix_bank_transfer_submissions_id", "bank_transfer_submissions", ["id"])
    op.create_index("ix_bank_transfer_submissions_order_id", "bank_transfer_submissions", ["order_id"])
    op.create_index("ix_bank_transfer_submissions_buyer_user_id", "bank_transfer_submissions", ["buyer_user_id"])


def downgrade() -> None:
    op.drop_index("ix_bank_transfer_submissions_buyer_user_id", table_name="bank_transfer_submissions")
    op.drop_index("ix_bank_transfer_submissions_order_id", table_name="bank_transfer_submissions")
    op.drop_index("ix_bank_transfer_submissions_id", table_name="bank_transfer_submissions")
    op.drop_table("bank_transfer_submissions")
