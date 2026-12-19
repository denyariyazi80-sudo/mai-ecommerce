"""Repair missing starter ad inventory and courier providers on existing installs.

The migration is deliberately idempotent: it only inserts missing stable codes.
It does not overwrite administrator pricing, capacity, or enablement choices.
"""
from datetime import datetime, timezone

from alembic import op
import sqlalchemy as sa

revision = "0038_admin_seed_repair"
down_revision = "0037_engagement_seed"
branch_labels = None
depends_on = None

AD_SLOTS = [
    ("homepage_featured", "Produk Unggulan Beranda", "homepage", "Produk UMKM pilihan pada halaman utama", 0, 8),
    ("category_featured", "Produk Unggulan Kategori", "category", "Produk promosi pada halaman kategori", 0, 8),
    ("game_promotion", "Promosi Campaign & Game", "game", "Produk promosi untuk campaign dan aktivitas game", 0, 5),
    ("external_homepage_banner", "Banner Utama Beranda", "external_homepage", "Banner utama untuk brand/perusahaan pihak ketiga di halaman depan RAMEIN.", 0, 1),
    ("external_homepage_strip", "Banner Strip Beranda", "external_homepage", "Slot banner horizontal di area pilihan dan rekomendasi halaman depan.", 0, 2),
    ("external_category_banner", "Banner Halaman Kategori", "external_category", "Materi iklan brand pada halaman kategori produk.", 0, 2),
    ("external_campaign_feature", "Area Kampanye Sponsor", "external_campaign", "Penempatan sponsor untuk kampanye tematik dan promosi khusus RAMEIN.", 0, 3),
]

COURIERS = [
    ("manual", "Ekspedisi manual", True),
    ("jne", "JNE", False),
    ("jnt", "J&T Express", False),
    ("sicepat", "SiCepat", False),
    ("pos_indonesia", "Pos Indonesia", False),
]


def upgrade() -> None:
    bind = op.get_bind()
    tables = set(sa.inspect(bind).get_table_names())
    now = datetime.now(timezone.utc)

    if "ad_slots" in tables:
        existing = set(bind.execute(sa.text("SELECT code FROM ad_slots")).scalars())
        for code, name, placement, description, price, capacity in AD_SLOTS:
            if code in existing:
                continue
            bind.execute(
                sa.text(
                    "INSERT INTO ad_slots "
                    "(code, name, placement, description, daily_price_idr, max_active_campaigns, is_active) "
                    "VALUES (:code, :name, :placement, :description, :price, :capacity, TRUE)"
                ),
                {"code": code, "name": name, "placement": placement,
                 "description": description, "price": price, "capacity": capacity},
            )

    if "courier_providers" in tables:
        existing = set(bind.execute(sa.text("SELECT code FROM courier_providers")).scalars())
        for code, display_name, production_enabled in COURIERS:
            if code in existing:
                continue
            bind.execute(
                sa.text(
                    "INSERT INTO courier_providers "
                    "(code, display_name, integration_type, enabled, production_enabled, created_at) "
                    "VALUES (:code, :display_name, 'manual', TRUE, :production_enabled, :created_at)"
                ),
                {"code": code, "display_name": display_name,
                 "production_enabled": production_enabled, "created_at": now},
            )


def downgrade() -> None:
    # Keep operational inventory and provider records to avoid deleting
    # administrator changes or records created after this repair migration.
    pass
