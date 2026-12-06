"""Add verified-purchase product reviews."""
from alembic import op
import sqlalchemy as sa

revision = "0004_product_reviews"
down_revision = "0003_seller_shipment_tracking"
branch_labels = None
depends_on = None


def upgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    if "product_reviews" not in inspector.get_table_names():
        op.create_table(
            "product_reviews",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("product_id", sa.Integer(), nullable=False),
            sa.Column("order_id", sa.Integer(), nullable=False),
            sa.Column("user_id", sa.Integer(), nullable=False),
            sa.Column("rating", sa.Integer(), nullable=False),
            sa.Column("title", sa.String(length=120), nullable=False, server_default=""),
            sa.Column("comment", sa.String(length=2000), nullable=False, server_default=""),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.CheckConstraint("rating >= 1 AND rating <= 5", name="ck_product_review_rating"),
            sa.UniqueConstraint("user_id", "product_id", name="uq_product_review_user_product"),
        )
    inspector = sa.inspect(op.get_bind())
    indexes = {index["name"] for index in inspector.get_indexes("product_reviews")}
    for name, column in (
        ("ix_product_reviews_product_id", "product_id"),
        ("ix_product_reviews_order_id", "order_id"),
        ("ix_product_reviews_user_id", "user_id"),
    ):
        if name not in indexes:
            op.create_index(name, "product_reviews", [column])


def downgrade() -> None:
    if "product_reviews" in sa.inspect(op.get_bind()).get_table_names():
        op.drop_table("product_reviews")
