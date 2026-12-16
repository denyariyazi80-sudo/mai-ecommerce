"""Create third-party advertiser booking workflow.

Production schema, API route, and public inventory are verified by the guarded external ads workflow.
"""
from alembic import op
import sqlalchemy as sa

revision = "0036_external_ads"
down_revision = "0035_third_party_ad_slots"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    if sa.inspect(bind).has_table("external_ad_requests"):
        return
    op.create_table(
        "external_ad_requests",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("slot_id", sa.Integer(), sa.ForeignKey("ad_slots.id"), nullable=False),
        sa.Column("company_name", sa.String(160), nullable=False),
        sa.Column("contact_name", sa.String(120), nullable=False),
        sa.Column("email", sa.String(254), nullable=False),
        sa.Column("phone", sa.String(30), nullable=False),
        sa.Column("campaign_title", sa.String(160), nullable=False),
        sa.Column("objective", sa.Text(), nullable=False, server_default=""),
        sa.Column("creative_url", sa.String(1000), nullable=False),
        sa.Column("target_url", sa.String(1000), nullable=False),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("end_date", sa.Date(), nullable=False),
        sa.Column("quoted_price_idr", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("status", sa.String(24), nullable=False, server_default="pending_review"),
        sa.Column("payment_confirmed", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("admin_note", sa.String(500), nullable=False, server_default=""),
        sa.Column("impressions", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("clicks", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_external_ad_requests_slot_id", "external_ad_requests", ["slot_id"])
    op.create_index("ix_external_ad_requests_status", "external_ad_requests", ["status"])


def downgrade() -> None:
    if sa.inspect(op.get_bind()).has_table("external_ad_requests"):
        op.drop_table("external_ad_requests")
