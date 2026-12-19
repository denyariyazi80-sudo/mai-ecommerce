"""Seed usable default RAMEIN missions and game challenges.

Only inserts starter records when an active equivalent is not already present.
No cash-funded voucher or discount is created by this migration.
"""
from datetime import datetime, timezone

from alembic import op
import sqlalchemy as sa

revision = "0037_seed_initial_engagement_content"
down_revision = "0036_external_ads"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    now = datetime.now(timezone.utc)

    mission_table = sa.table(
        "buyer_missions",
        sa.column("title", sa.String),
        sa.column("description", sa.String),
        sa.column("mission_type", sa.String),
        sa.column("reward_points", sa.Integer),
        sa.column("is_active", sa.Boolean),
        sa.column("created_at", sa.DateTime(timezone=True)),
    )
    active_checkin = bind.execute(
        sa.select(mission_table.c.title).where(
            mission_table.c.is_active.is_(True),
            mission_table.c.mission_type == "daily_checkin",
        ).limit(1)
    ).first()
    if active_checkin is None:
        bind.execute(mission_table.insert().values(
            title="Check-in Harian RAMEIN",
            description="Kunjungi RAMEIN setiap hari dan klaim poin check-in.",
            mission_type="daily_checkin",
            reward_points=10,
            is_active=True,
            created_at=now,
        ))

    campaign_table = sa.table(
        "buyer_game_campaigns",
        sa.column("title", sa.String),
        sa.column("game_type", sa.String),
        sa.column("question", sa.String),
        sa.column("answer", sa.String),
        sa.column("prizes_json", sa.Text),
        sa.column("is_active", sa.Boolean),
        sa.column("starts_at", sa.DateTime(timezone=True)),
        sa.column("ends_at", sa.DateTime(timezone=True)),
        sa.column("created_at", sa.DateTime(timezone=True)),
    )
    starter_campaigns = [
        {
            "title": "Kuis Harian: Jawa Barat",
            "game_type": "quiz",
            "question": "Ibu kota Provinsi Jawa Barat adalah?",
            "answer": "Bandung",
        },
        {
            "title": "Tebak Kata: Produk Lokal",
            "game_type": "word",
            "question": "Lengkapi kalimat: produk dari daerah sendiri disebut produk ...",
            "answer": "lokal",
        },
        {
            "title": "Cocokkan Kartu: RAMEIN",
            "game_type": "memory",
            "question": "Pasangkan identitas RAMEIN: marketplace ...",
            "answer": "lokal",
        },
    ]
    for campaign in starter_campaigns:
        exists = bind.execute(
            sa.select(campaign_table.c.title).where(
                campaign_table.c.game_type == campaign["game_type"],
                campaign_table.c.is_active.is_(True),
            ).limit(1)
        ).first()
        if exists is None:
            bind.execute(campaign_table.insert().values(
                **campaign,
                prizes_json="[]",
                is_active=True,
                starts_at=None,
                ends_at=None,
                created_at=now,
            ))


def downgrade() -> None:
    bind = op.get_bind()
    if not sa.inspect(bind).has_table("buyer_game_campaigns"):
        return
    bind.execute(sa.text(
        "DELETE FROM buyer_game_campaigns WHERE title IN "
        "('Kuis Harian: Jawa Barat', 'Tebak Kata: Produk Lokal', 'Cocokkan Kartu: RAMEIN')"
    ))
    if sa.inspect(bind).has_table("buyer_missions"):
        bind.execute(sa.text(
            "DELETE FROM buyer_missions WHERE title = 'Check-in Harian RAMEIN'"
        ))
