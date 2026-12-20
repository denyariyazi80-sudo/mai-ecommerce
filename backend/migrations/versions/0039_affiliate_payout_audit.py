"""Add auditable affiliate commission payout confirmation on current mainline."""
from alembic import op
import sqlalchemy as sa

revision = "0039_affiliate_payout_audit"
down_revision = "0038_admin_seed_repair"
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if not inspector.has_table("affiliate_commissions"):
        return
    columns = {column["name"] for column in inspector.get_columns("affiliate_commissions")}
    if "payout_reference" not in columns:
        op.add_column("affiliate_commissions", sa.Column("payout_reference", sa.String(length=120), nullable=True))
    if "paid_by_user_id" not in columns:
        op.add_column("affiliate_commissions", sa.Column("paid_by_user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=True))
    if "paid_at" not in columns:
        op.add_column("affiliate_commissions", sa.Column("paid_at", sa.DateTime(timezone=True), nullable=True))


def downgrade():
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if not inspector.has_table("affiliate_commissions"):
        return
    columns = {column["name"] for column in inspector.get_columns("affiliate_commissions")}
    with op.batch_alter_table("affiliate_commissions") as batch:
        for name in ("paid_at", "paid_by_user_id", "payout_reference"):
            if name in columns:
                batch.drop_column(name)
