"""Add seller NIB and legal verification profiles."""

from alembic import op
import sqlalchemy as sa

revision = "0007_seller_legal_profiles"
down_revision = "0006_affiliate_referrals"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if "seller_legal_profiles" not in set(inspector.get_table_names()):
        op.create_table(
            "seller_legal_profiles",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
            sa.Column("nib_number", sa.String(length=13), nullable=False),
            sa.Column("business_entity_type", sa.String(length=30), nullable=False),
            sa.Column("kbli_code", sa.String(length=10), nullable=False),
            sa.Column("business_address", sa.String(length=500), nullable=False),
            sa.Column("legal_status", sa.String(length=20), nullable=False, server_default="pending_review"),
            sa.Column("verification_note", sa.String(length=500), nullable=True),
            sa.Column("reviewed_by_user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
            sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
            sa.UniqueConstraint("user_id", name="uq_seller_legal_profile_user"),
            sa.UniqueConstraint("nib_number", name="uq_seller_legal_profile_nib"),
            sa.CheckConstraint(
                "legal_status IN ('pending_review', 'verified', 'rejected')",
                name="ck_seller_legal_profile_status",
            ),
        )
    indexes = {item["name"] for item in sa.inspect(bind).get_indexes("seller_legal_profiles")}
    if "ix_seller_legal_profiles_user_id" not in indexes:
        op.create_index(
            "ix_seller_legal_profiles_user_id",
            "seller_legal_profiles",
            ["user_id"],
        )


def downgrade() -> None:
    bind = op.get_bind()
    if "seller_legal_profiles" in set(sa.inspect(bind).get_table_names()):
        indexes = {item["name"] for item in sa.inspect(bind).get_indexes("seller_legal_profiles")}
        if "ix_seller_legal_profiles_user_id" in indexes:
            op.drop_index("ix_seller_legal_profiles_user_id", table_name="seller_legal_profiles")
        op.drop_table("seller_legal_profiles")
