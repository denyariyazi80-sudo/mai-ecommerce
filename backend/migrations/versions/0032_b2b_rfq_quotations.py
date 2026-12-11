"""Add B2B request-for-quotation and seller quotation workflow."""
from alembic import op
import sqlalchemy as sa

revision = "0032_b2b_rfq_quotations"
down_revision = "0031_buyer_reward_cashouts"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if not inspector.has_table("b2b_rfq_requests"):
        op.create_table(
            "b2b_rfq_requests",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("buyer_user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
            sa.Column("title", sa.String(180), nullable=False),
            sa.Column("description", sa.String(3000), nullable=False, server_default=""),
            sa.Column("quantity", sa.Integer(), nullable=False),
            sa.Column("unit", sa.String(40), nullable=False, server_default="pcs"),
            sa.Column("target_price_idr", sa.Integer(), nullable=True),
            sa.Column("delivery_city", sa.String(120), nullable=False),
            sa.Column("needed_by", sa.Date(), nullable=True),
            sa.Column("status", sa.String(20), nullable=False, server_default="open"),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )
    inspector = sa.inspect(bind)
    indexes = {item["name"] for item in inspector.get_indexes("b2b_rfq_requests")}
    if "ix_b2b_rfq_requests_buyer_user_id" not in indexes:
        op.create_index("ix_b2b_rfq_requests_buyer_user_id", "b2b_rfq_requests", ["buyer_user_id"])

    if not inspector.has_table("b2b_quotations"):
        op.create_table(
            "b2b_quotations",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("rfq_id", sa.Integer(), sa.ForeignKey("b2b_rfq_requests.id"), nullable=False),
            sa.Column("store_id", sa.Integer(), sa.ForeignKey("stores.id"), nullable=False),
            sa.Column("seller_user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
            sa.Column("unit_price_idr", sa.Integer(), nullable=False),
            sa.Column("minimum_order_quantity", sa.Integer(), nullable=False, server_default="1"),
            sa.Column("lead_time_days", sa.Integer(), nullable=False, server_default="7"),
            sa.Column("notes", sa.String(1000), nullable=False, server_default=""),
            sa.Column("validity_days", sa.Integer(), nullable=False, server_default="7"),
            sa.Column("status", sa.String(20), nullable=False, server_default="sent"),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.UniqueConstraint("rfq_id", "store_id", name="uq_b2b_quote_rfq_store"),
        )
    inspector = sa.inspect(bind)
    indexes = {item["name"] for item in inspector.get_indexes("b2b_quotations")}
    for name, column in [
        ("ix_b2b_quotations_rfq_id", "rfq_id"),
        ("ix_b2b_quotations_store_id", "store_id"),
        ("ix_b2b_quotations_seller_user_id", "seller_user_id"),
    ]:
        if name not in indexes:
            op.create_index(name, "b2b_quotations", [column])


def downgrade() -> None:
    op.drop_table("b2b_quotations")
    op.drop_table("b2b_rfq_requests")
