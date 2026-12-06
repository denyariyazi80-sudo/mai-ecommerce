"""Add account profile and seller marketplace preferences."""

from alembic import op
import sqlalchemy as sa

revision = "0011_account_and_seller_preferences"
down_revision = "0010_seller_wallet_and_payouts"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    user_columns = {c["name"] for c in inspector.get_columns("users")}
    if "phone" not in user_columns:
        op.add_column("users", sa.Column("phone", sa.String(length=30), nullable=False, server_default=sa.text("''")))
    if "birth_date" not in user_columns:
        op.add_column("users", sa.Column("birth_date", sa.Date(), nullable=True))
    if "gender" not in user_columns:
        op.add_column("users", sa.Column("gender", sa.String(length=20), nullable=False, server_default=sa.text("'prefer_not_to_say'")))

    seller_columns = {c["name"] for c in inspector.get_columns("seller_applications")}
    if "store_name" not in seller_columns:
        op.add_column("seller_applications", sa.Column("store_name", sa.String(length=160), nullable=False, server_default=sa.text("''")))
    if "product_categories" not in seller_columns:
        op.add_column("seller_applications", sa.Column("product_categories", sa.String(length=500), nullable=False, server_default=sa.text("''")))
    if "mall_opt_in" not in seller_columns:
        op.add_column("seller_applications", sa.Column("mall_opt_in", sa.Boolean(), nullable=False, server_default=sa.false()))
    if "homepage_ads_opt_in" not in seller_columns:
        op.add_column("seller_applications", sa.Column("homepage_ads_opt_in", sa.Boolean(), nullable=False, server_default=sa.false()))
    if "game_promotion_opt_in" not in seller_columns:
        op.add_column("seller_applications", sa.Column("game_promotion_opt_in", sa.Boolean(), nullable=False, server_default=sa.false()))
    if "event_interests" not in seller_columns:
        op.add_column("seller_applications", sa.Column("event_interests", sa.String(length=500), nullable=False, server_default=sa.text("''")))


def downgrade() -> None:
    for name in ("event_interests", "game_promotion_opt_in", "homepage_ads_opt_in", "mall_opt_in", "product_categories", "store_name"):
        op.drop_column("seller_applications", name)
    for name in ("gender", "birth_date", "phone"):
        op.drop_column("users", name)
