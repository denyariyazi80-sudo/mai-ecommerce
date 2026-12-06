"""Add seller ad slots and campaign bookings."""
from alembic import op
import sqlalchemy as sa

revision = "0028_ad_campaigns"
down_revision = "0027_customer_support"
branch_labels = None
depends_on = None

def upgrade():
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if not inspector.has_table("ad_slots"):
        op.create_table(
        "ad_slots",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("code", sa.String(40), nullable=False, unique=True),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("placement", sa.String(40), nullable=False),
        sa.Column("description", sa.String(500), nullable=False, server_default=""),
        sa.Column("daily_price_idr", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("max_active_campaigns", sa.Integer(), nullable=False, server_default="5"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
    )
        op.create_index("ix_ad_slots_code", "ad_slots", ["code"])
        op.create_index("ix_ad_slots_placement", "ad_slots", ["placement"])
    if not inspector.has_table("ad_campaigns"):
        op.create_table(
        "ad_campaigns",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("seller_user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("product_id", sa.Integer(), sa.ForeignKey("products.id"), nullable=False),
        sa.Column("slot_id", sa.Integer(), sa.ForeignKey("ad_slots.id"), nullable=False),
        sa.Column("title", sa.String(160), nullable=False),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("end_date", sa.Date(), nullable=False),
        sa.Column("budget_idr", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("status", sa.String(24), nullable=False, server_default="pending_review"),
        sa.Column("admin_note", sa.String(500), nullable=False, server_default=""),
        sa.Column("impressions", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("clicks", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
        op.create_index("ix_ad_campaigns_seller_user_id", "ad_campaigns", ["seller_user_id"])
        op.create_index("ix_ad_campaigns_product_id", "ad_campaigns", ["product_id"])
        op.create_index("ix_ad_campaigns_slot_id", "ad_campaigns", ["slot_id"])
        op.create_index("ix_ad_campaigns_status", "ad_campaigns", ["status"])
    slots = sa.table("ad_slots", sa.column("code", sa.String), sa.column("name", sa.String), sa.column("placement", sa.String), sa.column("description", sa.String), sa.column("daily_price_idr", sa.Integer), sa.column("max_active_campaigns", sa.Integer), sa.column("is_active", sa.Boolean))
    if not inspector.has_table("ad_slots") or not bind.execute(sa.text("SELECT 1 FROM ad_slots LIMIT 1")).first():
        op.bulk_insert(slots, [
        {"code":"homepage_featured","name":"Produk Unggulan Beranda","placement":"homepage","description":"Produk UMKM pilihan pada halaman utama","daily_price_idr":0,"max_active_campaigns":8,"is_active":True},
        {"code":"category_featured","name":"Produk Unggulan Kategori","placement":"category","description":"Produk promosi pada halaman kategori","daily_price_idr":0,"max_active_campaigns":8,"is_active":True},
        {"code":"game_promotion","name":"Promosi Campaign & Game","placement":"game","description":"Produk promosi untuk campaign dan aktivitas game","daily_price_idr":0,"max_active_campaigns":5,"is_active":True},
    ])

def downgrade():
    op.drop_table("ad_campaigns")
    op.drop_table("ad_slots")
