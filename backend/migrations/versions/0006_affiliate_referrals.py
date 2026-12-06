"""Add referral codes and buyer attribution."""
from alembic import op
import sqlalchemy as sa

revision = "0006_affiliate_referrals"
down_revision = "0005_wishlist_items"
branch_labels = None
depends_on = None


def upgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    tables = set(inspector.get_table_names())
    if "referral_codes" not in tables:
        op.create_table(
            "referral_codes",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("user_id", sa.Integer(), nullable=False, unique=True),
            sa.Column("code", sa.String(length=24), nullable=False, unique=True),
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )
    if "referral_attributions" not in tables:
        op.create_table(
            "referral_attributions",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("referrer_user_id", sa.Integer(), nullable=False),
            sa.Column("referred_user_id", sa.Integer(), nullable=False, unique=True),
            sa.Column("referral_code", sa.String(length=24), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.CheckConstraint("referrer_user_id != referred_user_id", name="ck_referral_no_self_referral"),
        )
    for table, pairs in (
        ("referral_codes", (("ix_referral_codes_user_id", "user_id"), ("ix_referral_codes_code", "code"))),
        ("referral_attributions", (("ix_referral_attributions_referrer_user_id", "referrer_user_id"), ("ix_referral_attributions_referred_user_id", "referred_user_id"))),
    ):
        indexes = {index["name"] for index in sa.inspect(op.get_bind()).get_indexes(table)}
        for name, column in pairs:
            if name not in indexes:
                op.create_index(name, table, [column])


def downgrade() -> None:
    if "referral_attributions" in sa.inspect(op.get_bind()).get_table_names():
        op.drop_table("referral_attributions")
    if "referral_codes" in sa.inspect(op.get_bind()).get_table_names():
        op.drop_table("referral_codes")
