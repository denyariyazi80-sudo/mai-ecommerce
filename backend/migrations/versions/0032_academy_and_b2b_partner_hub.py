"""Add RAMEIN Academy enrolments and verified B2B partner applications."""

from datetime import datetime, timezone

import sqlalchemy as sa
from alembic import op

revision = "0032_academy_b2b_hub"
down_revision = "0031_buyer_reward_cashouts"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    if not inspector.has_table("academy_courses"):
        op.create_table(
            "academy_courses",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("slug", sa.String(120), nullable=False),
            sa.Column("title", sa.String(180), nullable=False),
            sa.Column("description", sa.Text(), nullable=False, server_default=""),
            sa.Column("category", sa.String(80), nullable=False, server_default="business"),
            sa.Column("level", sa.String(30), nullable=False, server_default="beginner"),
            sa.Column("duration_hours", sa.Integer(), nullable=False, server_default="4"),
            sa.Column("price_idr", sa.Integer(), nullable=False),
            sa.Column("is_published", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.UniqueConstraint("slug", name="uq_academy_course_slug"),
            sa.CheckConstraint("price_idr > 0", name="ck_academy_course_price_positive"),
            sa.CheckConstraint("duration_hours > 0", name="ck_academy_course_duration_positive"),
        )
    inspector = sa.inspect(bind)
    course_indexes = {item["name"] for item in inspector.get_indexes("academy_courses")}
    if "ix_academy_courses_slug" not in course_indexes:
        op.create_index("ix_academy_courses_slug", "academy_courses", ["slug"])

    if not inspector.has_table("academy_enrollments"):
        op.create_table(
            "academy_enrollments",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
            sa.Column("course_id", sa.Integer(), sa.ForeignKey("academy_courses.id"), nullable=False),
            sa.Column("status", sa.String(24), nullable=False, server_default="pending_payment"),
            sa.Column("payment_reference", sa.String(120), nullable=False, server_default=""),
            sa.Column("admin_note", sa.String(500), nullable=False, server_default=""),
            sa.Column("reviewed_by_user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
            sa.Column("payment_verified_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
            sa.UniqueConstraint("user_id", "course_id", name="uq_academy_enrollment_user_course"),
            sa.CheckConstraint(
                "status IN ('pending_payment', 'pending_review', 'active', 'completed', 'rejected', 'cancelled')",
                name="ck_academy_enrollment_status",
            ),
        )
    inspector = sa.inspect(bind)
    enrollment_indexes = {item["name"] for item in inspector.get_indexes("academy_enrollments")}
    for name, column in [("ix_academy_enrollments_user_id", "user_id"), ("ix_academy_enrollments_course_id", "course_id")]:
        if name not in enrollment_indexes:
            op.create_index(name, "academy_enrollments", [column])

    if not inspector.has_table("b2b_partner_applications"):
        op.create_table(
            "b2b_partner_applications",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
            sa.Column("legal_profile_id", sa.Integer(), sa.ForeignKey("seller_legal_profiles.id"), nullable=False),
            sa.Column("business_name", sa.String(180), nullable=False),
            sa.Column("partner_type", sa.String(32), nullable=False),
            sa.Column("product_categories", sa.String(500), nullable=False),
            sa.Column("monthly_capacity_units", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("minimum_order_quantity", sa.Integer(), nullable=False, server_default="1"),
            sa.Column("service_area", sa.String(300), nullable=False, server_default=""),
            sa.Column("business_description", sa.String(1200), nullable=False, server_default=""),
            sa.Column("status", sa.String(24), nullable=False, server_default="pending_review"),
            sa.Column("review_note", sa.String(500), nullable=False, server_default=""),
            sa.Column("reviewed_by_user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
            sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
            sa.UniqueConstraint("user_id", name="uq_b2b_partner_application_user"),
            sa.CheckConstraint(
                "partner_type IN ('supplier', 'distributor', 'brand', 'reseller', 'institutional_buyer')",
                name="ck_b2b_partner_type",
            ),
            sa.CheckConstraint(
                "status IN ('pending_review', 'approved', 'rejected')",
                name="ck_b2b_partner_status",
            ),
            sa.CheckConstraint("monthly_capacity_units >= 0", name="ck_b2b_capacity_nonnegative"),
            sa.CheckConstraint("minimum_order_quantity >= 0", name="ck_b2b_moq_nonnegative"),
        )
    inspector = sa.inspect(bind)
    partner_indexes = {item["name"] for item in inspector.get_indexes("b2b_partner_applications")}
    for name, column in [
        ("ix_b2b_partner_applications_user_id", "user_id"),
        ("ix_b2b_partner_applications_legal_profile_id", "legal_profile_id"),
    ]:
        if name not in partner_indexes:
            op.create_index(name, "b2b_partner_applications", [column])

    # Starter curriculum: paid training is activated only after manual payment review.
    course_table = sa.table(
        "academy_courses",
        sa.column("slug", sa.String),
        sa.column("title", sa.String),
        sa.column("description", sa.Text),
        sa.column("category", sa.String),
        sa.column("level", sa.String),
        sa.column("duration_hours", sa.Integer),
        sa.column("price_idr", sa.Integer),
        sa.column("is_published", sa.Boolean),
        sa.column("created_at", sa.DateTime(timezone=True)),
    )
    seeds = [
        {
            "slug": "umkm-siap-masuk-b2b",
            "title": "UMKM Siap Masuk Pasar B2B",
            "description": "Persiapan profil usaha, legalitas, katalog, kapasitas suplai, MOQ, penawaran, dan negosiasi untuk mulai berdagang dengan bisnis lain.",
            "category": "b2b",
            "level": "beginner",
            "duration_hours": 6,
            "price_idr": 149000,
            "is_published": True,
            "created_at": datetime.now(timezone.utc),
        },
        {
            "slug": "keuangan-dan-hpp-umkm",
            "title": "Keuangan dan HPP untuk UMKM",
            "description": "Menyusun harga pokok produksi, harga jual, arus kas, pencatatan sederhana, dan perhitungan margin agar siap menerima pesanan grosir.",
            "category": "finance",
            "level": "beginner",
            "duration_hours": 5,
            "price_idr": 129000,
            "is_published": True,
            "created_at": datetime.now(timezone.utc),
        },
        {
            "slug": "digital-marketing-social-commerce",
            "title": "Digital Marketing dan Social Commerce",
            "description": "Membangun katalog digital, konten produk, promosi, reseller, affiliate, dan strategi mengubah jangkauan digital menjadi penjualan.",
            "category": "marketing",
            "level": "intermediate",
            "duration_hours": 6,
            "price_idr": 179000,
            "is_published": True,
            "created_at": datetime.now(timezone.utc),
        },
    ]
    existing_slugs = set(bind.execute(sa.select(course_table.c.slug)).scalars().all())
    for item in seeds:
        if item["slug"] not in existing_slugs:
            bind.execute(course_table.insert().values(**item))


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if inspector.has_table("b2b_partner_applications"):
        for name in ["ix_b2b_partner_applications_legal_profile_id", "ix_b2b_partner_applications_user_id"]:
            if name in {item["name"] for item in inspector.get_indexes("b2b_partner_applications")}:
                op.drop_index(name, table_name="b2b_partner_applications")
        op.drop_table("b2b_partner_applications")
    if inspector.has_table("academy_enrollments"):
        for name in ["ix_academy_enrollments_course_id", "ix_academy_enrollments_user_id"]:
            if name in {item["name"] for item in inspector.get_indexes("academy_enrollments")}:
                op.drop_index(name, table_name="academy_enrollments")
        op.drop_table("academy_enrollments")
    if inspector.has_table("academy_courses"):
        if "ix_academy_courses_slug" in {item["name"] for item in inspector.get_indexes("academy_courses")}:
            op.drop_index("ix_academy_courses_slug", table_name="academy_courses")
        op.drop_table("academy_courses")
