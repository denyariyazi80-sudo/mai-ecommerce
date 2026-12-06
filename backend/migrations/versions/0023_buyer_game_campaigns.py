"""Add configurable RAMEIN game campaigns."""
from alembic import op
import sqlalchemy as sa

revision = "0023_buyer_game_campaigns"
down_revision = "0022_buyer_games"
branch_labels = None
depends_on = None

def upgrade():
    if not sa.inspect(op.get_bind()).has_table("buyer_game_campaigns"):
        op.create_table(
            "buyer_game_campaigns",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("title", sa.String(120), nullable=False),
            sa.Column("game_type", sa.String(24), nullable=False),
            sa.Column("question", sa.String(500), nullable=False, server_default=""),
            sa.Column("answer", sa.String(120), nullable=False, server_default=""),
            sa.Column("prizes_json", sa.Text(), nullable=False, server_default="[]"),
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("starts_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("ends_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_buyer_game_campaigns_game_type", "buyer_game_campaigns", ["game_type"])

def downgrade():
    if sa.inspect(op.get_bind()).has_table("buyer_game_campaigns"):
        op.drop_table("buyer_game_campaigns")
