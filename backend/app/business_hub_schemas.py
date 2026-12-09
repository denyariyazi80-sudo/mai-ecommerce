from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class AcademyCourseCreate(BaseModel):
    slug: str = Field(min_length=3, max_length=120, pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
    title: str = Field(min_length=4, max_length=180)
    description: str = Field(min_length=20, max_length=5000)
    category: str = Field(default="business", min_length=2, max_length=80)
    level: str = Field(default="beginner", pattern=r"^(beginner|intermediate|advanced)$")
    duration_hours: int = Field(default=4, ge=1, le=500)
    price_idr: int = Field(gt=0, le=100_000_000)
    is_published: bool = True


class AcademyCourseResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    slug: str
    title: str
    description: str
    category: str
    level: str
    duration_hours: int
    price_idr: int
    is_published: bool
    created_at: datetime


class AcademyEnrollmentResponse(BaseModel):
    id: int
    user_id: int
    student_name: str
    student_email: str
    course_id: int
    course_title: str
    course_price_idr: int
    status: str
    payment_reference: str
    admin_note: str
    created_at: datetime


class AcademyPaymentReference(BaseModel):
    payment_reference: str = Field(min_length=4, max_length=120)


class AcademyReviewRequest(BaseModel):
    note: str = Field(default="", max_length=500)


class B2BPartnerApplicationCreate(BaseModel):
    business_name: str = Field(min_length=2, max_length=180)
    partner_type: str = Field(pattern=r"^(supplier|distributor|brand|reseller|institutional_buyer)$")
    product_categories: str = Field(min_length=2, max_length=500)
    monthly_capacity_units: int = Field(default=0, ge=0, le=100_000_000)
    minimum_order_quantity: int = Field(default=1, ge=0, le=10_000_000)
    service_area: str = Field(default="", max_length=300)
    business_description: str = Field(default="", max_length=1200)


class B2BPartnerApplicationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    user_id: int
    contact_name: str
    contact_email: str
    nib_number: str
    business_entity_type: str
    kbli_code: str
    business_address: str
    business_name: str
    partner_type: str
    product_categories: str
    monthly_capacity_units: int
    minimum_order_quantity: int
    service_area: str
    business_description: str
    status: str
    review_note: str
    submitted_at: datetime
    reviewed_at: datetime | None


class B2BPartnerPublicResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    business_name: str
    partner_type: str
    product_categories: str
    monthly_capacity_units: int
    minimum_order_quantity: int
    service_area: str
    business_description: str
