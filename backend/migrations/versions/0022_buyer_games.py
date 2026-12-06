"""Add daily RAMEIN games and idempotent play records."""
from alembic import op
import sqlalchemy as sa

revision = "0022_buyer_games"
down_revision = "0021_buyer_missions_vouchers"
branch_labels = None
depends_on = None

def upgrade():
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if not inspector.has_table("buyer_game_plays"):
        op.create_table(
            "buyer_game_plays",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
            sa.Column("game_type", sa.String(length=24), nullable=False),
            sa.Column("play_date", sa.String(length=10), nullable=False),
            sa.Column("points_awarded", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("outcome", sa.String(length=80), nullable=False, server_default=""),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.UniqueConstraint("user_id", "game_type", "play_date", name="uq_buyer_game_daily_play"),
        )
    inspector = sa.inspect(bind)
    indexes = {item["name"] for item in inspector.get_indexes("buyer_game_plays")}
    if "ix_buyer_game_plays_user_id" not in indexes:
        op.create_index("ix_buyer_game_plays_user_id", "buyer_game_plays", ["user_id"])

def downgrade():
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if inspector.has_table("buyer_game_plays"):
        indexes = {item["name"] for item in inspector.get_indexes("buyer_game_plays")}
        if "ix_buyer_game_plays_user_id" in indexes:
            op.drop_index("ix_buyer_game_plays_user_id", table_name="buyer_game_plays")
        op.drop_table("buyer_game_plays")
