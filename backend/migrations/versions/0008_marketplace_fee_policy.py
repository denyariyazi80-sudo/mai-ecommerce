"""Add configurable marketplace fee policy."""

from alembic import op
import sqlalchemy as sa

revision = "0008_marketplace_fee_policy"
down_revision = "0007_seller_legal_profiles"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    tables = set(sa.inspect(bind).get_table_names())
    if "marketplace_fee_policies" not in tables:
        op.create_table(
            "marketplace_fee_policies",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("fee_rate_bps", sa.Integer(), nullable=False, server_default="100"),
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("updated_by_user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.current_timestamp()),
            sa.CheckConstraint("id = 1", name="ck_marketplace_fee_policy_singleton"),
            sa.CheckConstraint("fee_rate_bps >= 0 AND fee_rate_bps <= 1000", name="ck_marketplace_fee_rate_bps"),
        )
    result = bind.execute(sa.text("SELECT id FROM marketplace_fee_policies WHERE id = 1")).first()
    if result is None:
        bind.execute(
            sa.text(
                "INSERT INTO marketplace_fee_policies (id, fee_rate_bps, is_active, updated_at) "
                "VALUES (1, 100, TRUE, CURRENT_TIMESTAMP)"
            )
        )


def downgrade() -> None:
    if "marketplace_fee_policies" in set(sa.inspect(op.get_bind()).get_table_names()):
        op.drop_table("marketplace_fee_policies")
