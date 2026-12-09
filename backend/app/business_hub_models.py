from datetime import datetime, timezone

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class AcademyCourse(Base):
    __tablename__ = "academy_courses"
    __table_args__ = (
        UniqueConstraint("slug", name="uq_academy_course_slug"),
        CheckConstraint("price_idr > 0", name="ck_academy_course_price_positive"),
        CheckConstraint("duration_hours > 0", name="ck_academy_course_duration_positive"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    slug: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(180), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    category: Mapped[str] = mapped_column(String(80), nullable=False, default="business")
    level: Mapped[str] = mapped_column(String(30), nullable=False, default="beginner")
    duration_hours: Mapped[int] = mapped_column(Integer, nullable=False, default=4)
    price_idr: Mapped[int] = mapped_column(Integer, nullable=False)
    is_published: Mapped[bool] = mapped_column(nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class AcademyEnrollment(Base):
    __tablename__ = "academy_enrollments"
    __table_args__ = (
        UniqueConstraint("user_id", "course_id", name="uq_academy_enrollment_user_course"),
        CheckConstraint(
            "status IN ('pending_payment', 'pending_review', 'active', 'completed', 'rejected', 'cancelled')",
            name="ck_academy_enrollment_status",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    course_id: Mapped[int] = mapped_column(ForeignKey("academy_courses.id"), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="pending_payment")
    payment_reference: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    admin_note: Mapped[str] = mapped_column(String(500), nullable=False, default="")
    reviewed_by_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    payment_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)
    course: Mapped[AcademyCourse] = relationship(lazy="joined")
    user: Mapped["User"] = relationship("User", foreign_keys=[user_id], lazy="joined")


class B2BPartnerApplication(Base):
    __tablename__ = "b2b_partner_applications"
    __table_args__ = (
        UniqueConstraint("user_id", name="uq_b2b_partner_application_user"),
        CheckConstraint(
            "partner_type IN ('supplier', 'distributor', 'brand', 'reseller', 'institutional_buyer')",
            name="ck_b2b_partner_type",
        ),
        CheckConstraint(
            "status IN ('pending_review', 'approved', 'rejected')",
            name="ck_b2b_partner_status",
        ),
        CheckConstraint("monthly_capacity_units >= 0", name="ck_b2b_capacity_nonnegative"),
        CheckConstraint("minimum_order_quantity >= 0", name="ck_b2b_moq_nonnegative"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    legal_profile_id: Mapped[int] = mapped_column(ForeignKey("seller_legal_profiles.id"), nullable=False, index=True)
    business_name: Mapped[str] = mapped_column(String(180), nullable=False)
    partner_type: Mapped[str] = mapped_column(String(32), nullable=False)
    product_categories: Mapped[str] = mapped_column(String(500), nullable=False)
    monthly_capacity_units: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    minimum_order_quantity: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    service_area: Mapped[str] = mapped_column(String(300), nullable=False, default="")
    business_description: Mapped[str] = mapped_column(String(1200), nullable=False, default="")
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="pending_review")
    review_note: Mapped[str] = mapped_column(String(500), nullable=False, default="")
    reviewed_by_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    submitted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    user: Mapped["User"] = relationship("User", foreign_keys=[user_id], lazy="joined")
    legal_profile: Mapped["SellerLegalProfile"] = relationship("SellerLegalProfile", foreign_keys=[legal_profile_id], lazy="joined")
