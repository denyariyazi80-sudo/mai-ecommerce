"""Create buyer wishlist table."""
from alembic import op
import sqlalchemy as sa

revision = "0005_wishlist_items"
down_revision = "0004_product_reviews"
branch_labels = None
depends_on = None


def upgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    if "wishlist_items" not in inspector.get_table_names():
        op.create_table(
            "wishlist_items",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("user_id", sa.Integer(), nullable=False),
            sa.Column("product_id", sa.Integer(), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.UniqueConstraint("user_id", "product_id", name="uq_wishlist_user_product"),
        )
    indexes = {index["name"] for index in sa.inspect(op.get_bind()).get_indexes("wishlist_items")}
    for name, column in (
        ("ix_wishlist_items_user_id", "user_id"),
        ("ix_wishlist_items_product_id", "product_id"),
    ):
        if name not in indexes:
            op.create_index(name, "wishlist_items", [column])


def downgrade() -> None:
    if "wishlist_items" in sa.inspect(op.get_bind()).get_table_names():
        op.drop_table("wishlist_items")
