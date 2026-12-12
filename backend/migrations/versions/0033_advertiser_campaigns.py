"""Add advertiser profiles and paid external advertising campaigns."""
from alembic import op
import sqlalchemy as sa

revision = "0033_advertiser_campaigns"
down_revision = "0032_b2b_rfq_quotations"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if not inspector.has_table("advertiser_profiles"):
        op.create_table(
            "advertiser_profiles",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False, unique=True),
            sa.Column("business_name", sa.String(160), nullable=False),
            sa.Column("contact_name", sa.String(120), nullable=False),
            sa.Column("phone", sa.String(30), nullable=False),
            sa.Column("website_url", sa.String(500), nullable=False, server_default=""),
            sa.Column("tax_number", sa.String(40), nullable=False, server_default=""),
            sa.Column("status", sa.String(24), nullable=False, server_default="pending_review"),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )

    inspector = sa.inspect(bind)
    if not inspector.has_table("advertiser_campaigns"):
        op.create_table(
            "advertiser_campaigns",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("advertiser_user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
            sa.Column("slot_id", sa.Integer(), sa.ForeignKey("ad_slots.id"), nullable=False),
            sa.Column("title", sa.String(160), nullable=False),
            sa.Column("creative_url", sa.String(1000), nullable=False),
            sa.Column("destination_url", sa.String(1000), nullable=False),
            sa.Column("start_date", sa.Date(), nullable=False),
            sa.Column("end_date", sa.Date(), nullable=False),
            sa.Column("budget_idr", sa.Integer(), nullable=False),
            sa.Column("payment_order_id", sa.String(64), nullable=False, unique=True),
            sa.Column("payment_status", sa.String(24), nullable=False, server_default="unpaid"),
            sa.Column("status", sa.String(24), nullable=False, server_default="pending_payment"),
            sa.Column("admin_note", sa.String(500), nullable=False, server_default=""),
            sa.Column("impressions", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("clicks", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("paid_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )

    index_specs = [
        ("ix_advertiser_profiles_user_id", "advertiser_profiles", ["user_id"]),
        ("ix_advertiser_profiles_status", "advertiser_profiles", ["status"]),
        ("ix_advertiser_campaigns_advertiser_user_id", "advertiser_campaigns", ["advertiser_user_id"]),
        ("ix_advertiser_campaigns_slot_id", "advertiser_campaigns", ["slot_id"]),
        ("ix_advertiser_campaigns_payment_order_id", "advertiser_campaigns", ["payment_order_id"]),
        ("ix_advertiser_campaigns_payment_status", "advertiser_campaigns", ["payment_status"]),
        ("ix_advertiser_campaigns_status", "advertiser_campaigns", ["status"]),
    ]
    inspector = sa.inspect(bind)
    for name, table, columns in index_specs:
        if not any(index["name"] == name for index in inspector.get_indexes(table)):
            op.create_index(name, table, columns)
            inspector = sa.inspect(bind)


def downgrade() -> None:
    op.drop_table("advertiser_campaigns")
    op.drop_table("advertiser_profiles")
