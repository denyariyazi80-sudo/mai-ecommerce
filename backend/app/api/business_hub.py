from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.business_hub_models import AcademyCourse, AcademyEnrollment, B2BPartnerApplication
from app.business_hub_schemas import (
    AcademyCourseCreate,
    AcademyCourseResponse,
    AcademyEnrollmentResponse,
    AcademyPaymentReference,
    AcademyReviewRequest,
    B2BPartnerApplicationCreate,
    B2BPartnerApplicationResponse,
    B2BPartnerPublicResponse,
)
from app.db import get_db
from app.dependencies import get_current_user
from app.models import User
from app.seller_legal_models import SellerLegalProfile

router = APIRouter(tags=["RAMEIN Academy and B2B"])


def require_admin(current_user: User = Depends(get_current_user)) -> User:
    if current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Administrator access is required")
    return current_user


def _enrollment_response(item: AcademyEnrollment) -> dict:
    course = item.course
    return {
        "id": item.id,
        "user_id": item.user_id,
        "student_name": item.user.full_name if item.user else "",
        "student_email": item.user.email if item.user else "",
        "course_id": item.course_id,
        "course_title": course.title if course else "",
        "course_price_idr": course.price_idr if course else 0,
        "status": item.status,
        "payment_reference": item.payment_reference,
        "admin_note": item.admin_note,
        "created_at": item.created_at,
    }


def _partner_application_response(item: B2BPartnerApplication) -> dict:
    user = item.user
    legal = item.legal_profile
    return {
        "id": item.id,
        "user_id": item.user_id,
        "contact_name": user.full_name if user else "",
        "contact_email": user.email if user else "",
        "nib_number": legal.nib_number if legal else "",
        "business_entity_type": legal.business_entity_type if legal else "",
        "kbli_code": legal.kbli_code if legal else "",
        "business_address": legal.business_address if legal else "",
        "business_name": item.business_name,
        "partner_type": item.partner_type,
        "product_categories": item.product_categories,
        "monthly_capacity_units": item.monthly_capacity_units,
        "minimum_order_quantity": item.minimum_order_quantity,
        "service_area": item.service_area,
        "business_description": item.business_description,
        "status": item.status,
        "review_note": item.review_note,
        "submitted_at": item.submitted_at,
        "reviewed_at": item.reviewed_at,
    }


@router.get("/academy/courses", response_model=list[AcademyCourseResponse])
def list_academy_courses(db: Session = Depends(get_db)):
    return list(
        db.scalars(
            select(AcademyCourse)
            .where(AcademyCourse.is_published.is_(True))
            .order_by(AcademyCourse.category.asc(), AcademyCourse.price_idr.asc())
        ).all()
    )


@router.post("/academy/courses", response_model=AcademyCourseResponse, status_code=201)
def create_academy_course(
    payload: AcademyCourseCreate,
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    course = AcademyCourse(**payload.model_dump())
    db.add(course)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Slug kelas sudah digunakan")
    db.refresh(course)
    return course


@router.post("/academy/courses/{course_id}/enroll", response_model=AcademyEnrollmentResponse, status_code=201)
def enroll_academy_course(
    course_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    course = db.get(AcademyCourse, course_id)
    if course is None or not course.is_published:
        raise HTTPException(status_code=404, detail="Kelas tidak ditemukan atau belum dipublikasikan")
    existing = db.scalar(
        select(AcademyEnrollment).where(
            AcademyEnrollment.user_id == current_user.id,
            AcademyEnrollment.course_id == course_id,
        )
    )
    if existing and existing.status not in {"rejected", "cancelled"}:
        raise HTTPException(status_code=409, detail="Kamu sudah memiliki pendaftaran untuk kelas ini")
    if existing:
        existing.status = "pending_payment"
        existing.payment_reference = ""
        existing.admin_note = ""
        existing.reviewed_by_user_id = None
        existing.payment_verified_at = None
        existing.updated_at = datetime.now(timezone.utc)
        enrollment = existing
    else:
        enrollment = AcademyEnrollment(user_id=current_user.id, course_id=course_id)
        db.add(enrollment)
    db.commit()
    db.refresh(enrollment)
    return _enrollment_response(enrollment)


@router.get("/academy/enrollments/me", response_model=list[AcademyEnrollmentResponse])
def list_my_academy_enrollments(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    items = db.scalars(
        select(AcademyEnrollment)
        .where(AcademyEnrollment.user_id == current_user.id)
        .order_by(AcademyEnrollment.created_at.desc())
    ).all()
    return [_enrollment_response(item) for item in items]


@router.post("/academy/enrollments/{enrollment_id}/payment-reference", response_model=AcademyEnrollmentResponse)
def submit_academy_payment_reference(
    enrollment_id: int,
    payload: AcademyPaymentReference,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    enrollment = db.get(AcademyEnrollment, enrollment_id)
    if enrollment is None or enrollment.user_id != current_user.id:
        raise HTTPException(status_code=404, detail="Pendaftaran kelas tidak ditemukan")
    if enrollment.status != "pending_payment":
        raise HTTPException(status_code=409, detail="Pendaftaran tidak sedang menunggu pembayaran")
    enrollment.payment_reference = payload.payment_reference.strip()
    enrollment.status = "pending_review"
    enrollment.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(enrollment)
    return _enrollment_response(enrollment)


@router.get("/admin/academy/enrollments", response_model=list[AcademyEnrollmentResponse])
def list_academy_enrollments(
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    items = db.scalars(select(AcademyEnrollment).order_by(AcademyEnrollment.created_at.asc())).all()
    return [_enrollment_response(item) for item in items]


@router.post("/admin/academy/enrollments/{enrollment_id}/activate", response_model=AcademyEnrollmentResponse)
def activate_academy_enrollment(
    enrollment_id: int,
    payload: AcademyReviewRequest,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    enrollment = db.get(AcademyEnrollment, enrollment_id)
    if enrollment is None:
        raise HTTPException(status_code=404, detail="Pendaftaran kelas tidak ditemukan")
    if enrollment.status != "pending_review":
        raise HTTPException(status_code=409, detail="Pendaftaran belum siap diverifikasi")
    if not enrollment.payment_reference.strip():
        raise HTTPException(status_code=409, detail="Referensi pembayaran belum dikirim")
    enrollment.status = "active"
    enrollment.reviewed_by_user_id = admin.id
    enrollment.payment_verified_at = datetime.now(timezone.utc)
    enrollment.admin_note = payload.note
    enrollment.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(enrollment)
    return _enrollment_response(enrollment)


@router.post("/admin/academy/enrollments/{enrollment_id}/reject", response_model=AcademyEnrollmentResponse)
def reject_academy_enrollment(
    enrollment_id: int,
    payload: AcademyReviewRequest,
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    enrollment = db.get(AcademyEnrollment, enrollment_id)
    if enrollment is None:
        raise HTTPException(status_code=404, detail="Pendaftaran kelas tidak ditemukan")
    if enrollment.status not in {"pending_payment", "pending_review"}:
        raise HTTPException(status_code=409, detail="Pendaftaran tidak dapat ditolak pada status ini")
    enrollment.status = "rejected"
    enrollment.admin_note = payload.note or "Pendaftaran ditolak oleh admin"
    enrollment.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(enrollment)
    return _enrollment_response(enrollment)


@router.post("/b2b/partner-applications", response_model=B2BPartnerApplicationResponse, status_code=201)
def submit_b2b_partner_application(
    payload: B2BPartnerApplicationCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if current_user.role != "seller":
        raise HTTPException(status_code=403, detail="Akun seller aktif diperlukan untuk mengajukan kemitraan B2B")
    legal_profile = db.scalar(
        select(SellerLegalProfile).where(
            SellerLegalProfile.user_id == current_user.id,
            SellerLegalProfile.legal_status == "verified",
        )
    )
    if legal_profile is None:
        raise HTTPException(status_code=403, detail="NIB dan profil legalitas harus diverifikasi sebelum pengajuan B2B")
    existing = db.scalar(
        select(B2BPartnerApplication).where(B2BPartnerApplication.user_id == current_user.id)
    )
    values = payload.model_dump()
    if existing and existing.status in {"pending_review", "approved"}:
        raise HTTPException(status_code=409, detail="Pengajuan kemitraan B2B sudah tercatat")
    if existing:
        for key, value in values.items():
            setattr(existing, key, value)
        existing.legal_profile_id = legal_profile.id
        existing.status = "pending_review"
        existing.review_note = ""
        existing.reviewed_by_user_id = None
        existing.reviewed_at = None
        existing.submitted_at = datetime.now(timezone.utc)
        application = existing
    else:
        application = B2BPartnerApplication(
            user_id=current_user.id,
            legal_profile_id=legal_profile.id,
            **values,
        )
        db.add(application)
    db.commit()
    db.refresh(application)
    return _partner_application_response(application)


@router.get("/b2b/partner-applications/me", response_model=B2BPartnerApplicationResponse)
def get_my_b2b_partner_application(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    application = db.scalar(
        select(B2BPartnerApplication).where(B2BPartnerApplication.user_id == current_user.id)
    )
    if application is None:
        raise HTTPException(status_code=404, detail="Belum ada pengajuan kemitraan B2B")
    return _partner_application_response(application)


@router.get("/b2b/partners", response_model=list[B2BPartnerPublicResponse])
def list_approved_b2b_partners(db: Session = Depends(get_db)):
    items = db.scalars(
        select(B2BPartnerApplication)
        .where(B2BPartnerApplication.status == "approved")
        .order_by(B2BPartnerApplication.business_name.asc())
    ).all()
    return items


@router.get("/admin/b2b/partner-applications", response_model=list[B2BPartnerApplicationResponse])
def list_b2b_partner_applications(
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    items = db.scalars(
        select(B2BPartnerApplication).order_by(B2BPartnerApplication.submitted_at.asc())
    ).all()
    return [_partner_application_response(item) for item in items]


@router.post("/admin/b2b/partner-applications/{application_id}/approve", response_model=B2BPartnerApplicationResponse)
def approve_b2b_partner_application(
    application_id: int,
    payload: AcademyReviewRequest,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    application = db.get(B2BPartnerApplication, application_id)
    if application is None:
        raise HTTPException(status_code=404, detail="Pengajuan mitra B2B tidak ditemukan")
    if application.status != "pending_review":
        raise HTTPException(status_code=409, detail="Hanya pengajuan yang menunggu review dapat disetujui")
    legal_profile = db.get(SellerLegalProfile, application.legal_profile_id)
    if legal_profile is None or legal_profile.legal_status != "verified":
        raise HTTPException(status_code=409, detail="Legalitas seller tidak lagi terverifikasi")
    application.status = "approved"
    application.review_note = payload.note
    application.reviewed_by_user_id = admin.id
    application.reviewed_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(application)
    return _partner_application_response(application)


@router.post("/admin/b2b/partner-applications/{application_id}/reject", response_model=B2BPartnerApplicationResponse)
def reject_b2b_partner_application(
    application_id: int,
    payload: AcademyReviewRequest,
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    application = db.get(B2BPartnerApplication, application_id)
    if application is None:
        raise HTTPException(status_code=404, detail="Pengajuan mitra B2B tidak ditemukan")
    if application.status != "pending_review":
        raise HTTPException(status_code=409, detail="Hanya pengajuan yang menunggu review dapat ditolak")
    application.status = "rejected"
    application.review_note = payload.note or "Pengajuan ditolak oleh admin"
    application.reviewed_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(application)
    return _partner_application_response(application)
