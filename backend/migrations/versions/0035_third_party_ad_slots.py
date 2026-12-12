"""Seed dedicated third-party advertising inventory slots."""
from alembic import op
import sqlalchemy as sa

revision = "0035_third_party_ad_slots"
down_revision = "0034_ramein_experience_logistics"
branch_labels = None
depends_on = None

SLOTS = [
    ("external_homepage_banner", "Banner Utama Beranda", "external_homepage", "Banner utama untuk brand/perusahaan pihak ketiga di halaman depan RAMEIN.", 0, 1),
    ("external_homepage_strip", "Banner Strip Beranda", "external_homepage", "Slot banner horizontal di area pilihan dan rekomendasi halaman depan.", 0, 2),
    ("external_category_banner", "Banner Halaman Kategori", "external_category", "Materi iklan brand pada halaman kategori produk.", 0, 2),
    ("external_campaign_feature", "Area Kampanye Sponsor", "external_campaign", "Penempatan sponsor untuk kampanye tematik dan promosi khusus RAMEIN.", 0, 3),
]

def upgrade() -> None:
    bind = op.get_bind()
    tables = set(sa.inspect(bind).get_table_names())
    if "ad_slots" not in tables:
        return
    existing = set(bind.execute(sa.text("SELECT code FROM ad_slots")).scalars())
    for code, name, placement, description, price, capacity in SLOTS:
        if code in existing:
            continue
        bind.execute(
            sa.text(
                "INSERT INTO ad_slots "
                "(code, name, placement, description, daily_price_idr, max_active_campaigns, is_active) "
                "VALUES (:code, :name, :placement, :description, :price, :capacity, TRUE)"
            ),
            {"code": code, "name": name, "placement": placement, "description": description, "price": price, "capacity": capacity},
        )

def downgrade() -> None:
    bind = op.get_bind()
    if "ad_slots" in sa.inspect(bind).get_table_names():
        bind.execute(sa.text("DELETE FROM ad_slots WHERE code IN :codes").bindparams(
            sa.bindparam("codes", expanding=True)
        ), {"codes": [row[0] for row in SLOTS]})
