"""Add RAMEIN experience reviews and logistics foundation."""

from datetime import datetime, timezone

from alembic import op
import sqlalchemy as sa

revision = "0034_ramein_experience_logistics"
down_revision = "0033_merge_academy_rfq_heads"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    required_tables = {
        "seller_experience_reviews",
        "delivery_experience_reviews",
        "courier_providers",
        "shipments",
        "shipment_events",
    }
    existing_tables = set(inspector.get_table_names())
    # Some legacy deployments create ORM metadata before Alembic revisions.
    # If the complete feature schema is already present, seed missing provider
    # choices and let Alembic record this revision without recreating tables.
    if required_tables.issubset(existing_tables):
        existing_codes = set(bind.execute(sa.text("SELECT code FROM courier_providers")).scalars())
        now = datetime.now(timezone.utc)
        provider_rows = [
            ("manual", "Ekspedisi manual"),
            ("jne", "JNE"),
            ("jnt", "J&T Express"),
            ("sicepat", "SiCepat"),
            ("pos_indonesia", "Pos Indonesia"),
        ]
        for code, display_name in provider_rows:
            if code not in existing_codes:
                bind.execute(sa.text(
                    "INSERT INTO courier_providers "
                    "(code, display_name, integration_type, enabled, production_enabled, created_at) "
                    "VALUES (:code, :display_name, 'manual', :enabled, :production_enabled, :created_at)"
                ), {
                    "code": code,
                    "display_name": display_name,
                    "enabled": True,
                    "production_enabled": code == "manual",
                    "created_at": now,
                })
        return
    op.create_table(
        "seller_experience_reviews",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("seller_order_id", sa.Integer(), sa.ForeignKey("seller_orders.id"), nullable=False),
        sa.Column("order_id", sa.Integer(), sa.ForeignKey("orders.id"), nullable=False),
        sa.Column("store_id", sa.Integer(), sa.ForeignKey("stores.id"), nullable=False),
        sa.Column("buyer_user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("rating", sa.Integer(), nullable=False),
        sa.Column("communication_rating", sa.Integer(), nullable=False),
        sa.Column("fulfillment_rating", sa.Integer(), nullable=False),
        sa.Column("comment", sa.Text(), nullable=False, server_default=""),
        sa.Column("moderation_status", sa.String(20), nullable=False, server_default="published"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("seller_order_id", "buyer_user_id", name="uq_seller_review_order_buyer"),
        sa.CheckConstraint("rating >= 1 AND rating <= 5", name="ck_seller_review_rating"),
        sa.CheckConstraint("communication_rating >= 1 AND communication_rating <= 5", name="ck_seller_review_communication"),
        sa.CheckConstraint("fulfillment_rating >= 1 AND fulfillment_rating <= 5", name="ck_seller_review_fulfillment"),
    )
    op.create_index("ix_seller_experience_reviews_seller_order_id", "seller_experience_reviews", ["seller_order_id"])
    op.create_index("ix_seller_experience_reviews_order_id", "seller_experience_reviews", ["order_id"])
    op.create_index("ix_seller_experience_reviews_store_id", "seller_experience_reviews", ["store_id"])
    op.create_index("ix_seller_experience_reviews_buyer_user_id", "seller_experience_reviews", ["buyer_user_id"])

    op.create_table(
        "delivery_experience_reviews",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("seller_order_id", sa.Integer(), sa.ForeignKey("seller_orders.id"), nullable=False),
        sa.Column("buyer_user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("courier_name", sa.String(80), nullable=False, server_default="Belum ditentukan"),
        sa.Column("rating", sa.Integer(), nullable=False),
        sa.Column("punctuality_rating", sa.Integer(), nullable=False),
        sa.Column("handling_rating", sa.Integer(), nullable=False),
        sa.Column("courier_attitude_rating", sa.Integer(), nullable=False),
        sa.Column("comment", sa.Text(), nullable=False, server_default=""),
        sa.Column("moderation_status", sa.String(20), nullable=False, server_default="published"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("seller_order_id", "buyer_user_id", name="uq_delivery_review_order_buyer"),
        sa.CheckConstraint("rating >= 1 AND rating <= 5", name="ck_delivery_review_rating"),
        sa.CheckConstraint("punctuality_rating >= 1 AND punctuality_rating <= 5", name="ck_delivery_review_punctuality"),
        sa.CheckConstraint("handling_rating >= 1 AND handling_rating <= 5", name="ck_delivery_review_handling"),
        sa.CheckConstraint("courier_attitude_rating >= 1 AND courier_attitude_rating <= 5", name="ck_delivery_review_attitude"),
    )
    op.create_index("ix_delivery_experience_reviews_seller_order_id", "delivery_experience_reviews", ["seller_order_id"])
    op.create_index("ix_delivery_experience_reviews_buyer_user_id", "delivery_experience_reviews", ["buyer_user_id"])

    op.create_table(
        "courier_providers",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("code", sa.String(40), nullable=False),
        sa.Column("display_name", sa.String(100), nullable=False),
        sa.Column("integration_type", sa.String(20), nullable=False, server_default="manual"),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("production_enabled", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_courier_providers_code", "courier_providers", ["code"], unique=True)
    op.bulk_insert(
        sa.table("courier_providers",
            sa.column("code", sa.String), sa.column("display_name", sa.String),
            sa.column("integration_type", sa.String), sa.column("enabled", sa.Boolean),
            sa.column("production_enabled", sa.Boolean), sa.column("created_at", sa.DateTime(timezone=True)),
        ),
        [{"code": "manual", "display_name": "Ekspedisi manual", "integration_type": "manual",
          "enabled": True, "production_enabled": True,
          "created_at": datetime.now(timezone.utc)},
         {"code": "jne", "display_name": "JNE", "integration_type": "manual", "enabled": True, "production_enabled": False, "created_at": datetime.now(timezone.utc)},
         {"code": "jnt", "display_name": "J&T Express", "integration_type": "manual", "enabled": True, "production_enabled": False, "created_at": datetime.now(timezone.utc)},
         {"code": "sicepat", "display_name": "SiCepat", "integration_type": "manual", "enabled": True, "production_enabled": False, "created_at": datetime.now(timezone.utc)},
         {"code": "pos_indonesia", "display_name": "Pos Indonesia", "integration_type": "manual", "enabled": True, "production_enabled": False, "created_at": datetime.now(timezone.utc)}],
    )

    op.create_table(
        "shipments",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("seller_order_id", sa.Integer(), sa.ForeignKey("seller_orders.id"), nullable=False),
        sa.Column("courier_code", sa.String(40), nullable=False, server_default="manual"),
        sa.Column("service_code", sa.String(80), nullable=False, server_default=""),
        sa.Column("service_name", sa.String(100), nullable=False, server_default=""),
        sa.Column("tracking_number", sa.String(100), nullable=True),
        sa.Column("status", sa.String(24), nullable=False, server_default="booked"),
        sa.Column("shipping_cost_idr", sa.Integer(), nullable=True),
        sa.Column("provider_order_id", sa.String(120), nullable=True),
        sa.Column("label_url", sa.String(1000), nullable=True),
        sa.Column("shipped_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("delivered_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("seller_order_id", name="uq_shipment_seller_order"),
        sa.UniqueConstraint("courier_code", "tracking_number", name="uq_shipment_courier_tracking"),
    )
    op.create_index("ix_shipments_seller_order_id", "shipments", ["seller_order_id"])
    op.create_table(
        "shipment_events",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("shipment_id", sa.Integer(), sa.ForeignKey("shipments.id"), nullable=False),
        sa.Column("event_key", sa.String(160), nullable=False),
        sa.Column("status", sa.String(24), nullable=False),
        sa.Column("description", sa.Text(), nullable=False, server_default=""),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("shipment_id", "event_key", name="uq_shipment_event_key"),
    )
    op.create_index("ix_shipment_events_shipment_id", "shipment_events", ["shipment_id"])


def downgrade() -> None:
    op.drop_index("ix_shipment_events_shipment_id", table_name="shipment_events")
    op.drop_table("shipment_events")
    op.drop_index("ix_shipments_seller_order_id", table_name="shipments")
    op.drop_table("shipments")
    op.drop_index("ix_courier_providers_code", table_name="courier_providers")
    op.drop_table("courier_providers")
    op.drop_index("ix_delivery_experience_reviews_buyer_user_id", table_name="delivery_experience_reviews")
    op.drop_index("ix_delivery_experience_reviews_seller_order_id", table_name="delivery_experience_reviews")
    op.drop_table("delivery_experience_reviews")
    op.drop_index("ix_seller_experience_reviews_buyer_user_id", table_name="seller_experience_reviews")
    op.drop_index("ix_seller_experience_reviews_store_id", table_name="seller_experience_reviews")
    op.drop_index("ix_seller_experience_reviews_order_id", table_name="seller_experience_reviews")
    op.drop_index("ix_seller_experience_reviews_seller_order_id", table_name="seller_experience_reviews")
    op.drop_table("seller_experience_reviews")
