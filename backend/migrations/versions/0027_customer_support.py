"""Add customer support tickets and messages."""
from alembic import op
import sqlalchemy as sa

revision = "0027_customer_support"
down_revision = "0026_affiliate_commissions"
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if not inspector.has_table("support_tickets"):
        op.create_table(
            "support_tickets",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("ticket_number", sa.String(32), nullable=False, unique=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
            sa.Column("category", sa.String(32), nullable=False),
            sa.Column("subject", sa.String(160), nullable=False),
            sa.Column("status", sa.String(24), nullable=False, server_default="open"),
            sa.Column("priority", sa.String(16), nullable=False, server_default="normal"),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_support_tickets_ticket_number", "support_tickets", ["ticket_number"])
        op.create_index("ix_support_tickets_user_id", "support_tickets", ["user_id"])
    if not inspector.has_table("support_messages"):
        op.create_table(
            "support_messages",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("ticket_id", sa.Integer(), sa.ForeignKey("support_tickets.id"), nullable=False),
            sa.Column("sender_user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
            sa.Column("message", sa.Text(), nullable=False),
            sa.Column("is_internal", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_support_messages_ticket_id", "support_messages", ["ticket_id"])


def downgrade():
    op.drop_table("support_messages")
    op.drop_table("support_tickets")
