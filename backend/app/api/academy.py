from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.db import get_db
from app.dependencies import get_current_user
from app.models import User

router = APIRouter(prefix="/academy", tags=["RAMEIN Academy"])


class EnrollmentCreate(BaseModel):
    course_id: int = Field(gt=0)
    payment_reference: str = Field(default="", max_length=120)


class EnrollmentReview(BaseModel):
    status: str = Field(pattern=r"^(active|rejected)$")
    admin_note: str = Field(default="", max_length=500)


def _course(row):
    return dict(row._mapping)


@router.get("/courses")
def list_courses(db: Session = Depends(get_db)):
    rows = db.execute(text("""
        SELECT id, slug, title, description, category, level, duration_hours,
               price_idr, is_published, created_at
        FROM academy_courses
        WHERE is_published = TRUE
        ORDER BY created_at DESC, id ASC
    """)).all()
    return [_course(row) for row in rows]


@router.get("/courses/{slug}")
def get_course(slug: str, db: Session = Depends(get_db)):
    row = db.execute(text("""
        SELECT id, slug, title, description, category, level, duration_hours,
               price_idr, is_published, created_at
        FROM academy_courses
        WHERE slug = :slug AND is_published = TRUE
    """), {"slug": slug}).first()
    if row is None:
        raise HTTPException(status_code=404, detail="Kursus tidak ditemukan")
    return _course(row)


@router.post("/enrollments", status_code=201)
def enroll(payload: EnrollmentCreate, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    course = db.execute(text("""
        SELECT id FROM academy_courses WHERE id = :course_id AND is_published = TRUE
    """), {"course_id": payload.course_id}).first()
    if course is None:
        raise HTTPException(status_code=404, detail="Kursus tidak ditemukan atau belum dipublikasikan")
    existing = db.execute(text("""
        SELECT id, status FROM academy_enrollments
        WHERE user_id = :user_id AND course_id = :course_id
    """), {"user_id": current_user.id, "course_id": payload.course_id}).first()
    if existing:
        raise HTTPException(status_code=409, detail=f"Anda sudah terdaftar pada kursus ini (status: {existing.status})")
    now = datetime.now(timezone.utc)
    result = db.execute(text("""
        INSERT INTO academy_enrollments
          (user_id, course_id, status, payment_reference, admin_note,
           reviewed_by_user_id, payment_verified_at, created_at, updated_at)
        VALUES
          (:user_id, :course_id, 'pending_payment', :payment_reference, '',
           NULL, NULL, :created_at, :updated_at)
        RETURNING id, user_id, course_id, status, payment_reference, admin_note,
                  reviewed_by_user_id, payment_verified_at, created_at, updated_at
    """), {
        "user_id": current_user.id, "course_id": payload.course_id,
        "payment_reference": payload.payment_reference.strip(),
        "created_at": now, "updated_at": now,
    }).first()
    db.commit()
    return _course(result)


@router.get("/my-enrollments")
def my_enrollments(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.execute(text("""
        SELECT e.id, e.status, e.payment_reference, e.admin_note,
               e.payment_verified_at, e.created_at, e.updated_at,
               c.id AS course_id, c.slug, c.title, c.description, c.category,
               c.level, c.duration_hours, c.price_idr
        FROM academy_enrollments e
        JOIN academy_courses c ON c.id = e.course_id
        WHERE e.user_id = :user_id
        ORDER BY e.created_at DESC
    """), {"user_id": current_user.id}).all()
    return [_course(row) for row in rows]


def require_academy_admin(current_user: User = Depends(get_current_user)) -> User:
    if current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Akses administrator diperlukan")
    return current_user


@router.get("/admin/enrollments")
def admin_enrollments(status: str = "pending_payment", _admin: User = Depends(require_academy_admin), db: Session = Depends(get_db)):
    allowed = {"pending_payment", "pending_review", "active", "completed", "rejected", "cancelled"}
    if status not in allowed:
        raise HTTPException(status_code=422, detail="Status pendaftaran tidak valid")
    rows = db.execute(text("""
        SELECT e.id, e.user_id, u.full_name, u.email, e.course_id, c.title AS course_title,
               e.status, e.payment_reference, e.admin_note, e.created_at
        FROM academy_enrollments e
        JOIN academy_courses c ON c.id = e.course_id
        JOIN users u ON u.id = e.user_id
        WHERE e.status = :status
        ORDER BY e.created_at ASC
    """), {"status": status}).all()
    return [_course(row) for row in rows]


@router.post("/admin/enrollments/{enrollment_id}/review")
def review_enrollment(enrollment_id: int, payload: EnrollmentReview, admin: User = Depends(require_academy_admin), db: Session = Depends(get_db)):
    enrollment = db.execute(text("""
        SELECT id, status FROM academy_enrollments WHERE id = :id
    """), {"id": enrollment_id}).first()
    if enrollment is None:
        raise HTTPException(status_code=404, detail="Pendaftaran tidak ditemukan")
    if enrollment.status not in {"pending_payment", "pending_review"}:
        raise HTTPException(status_code=409, detail="Pendaftaran sudah diproses")
    now = datetime.now(timezone.utc)
    new_status = payload.status
    db.execute(text("""
        UPDATE academy_enrollments
        SET status = :status, admin_note = :note, reviewed_by_user_id = :admin_id,
            payment_verified_at = CASE WHEN :status = 'active' THEN :now ELSE payment_verified_at END,
            updated_at = :now
        WHERE id = :id
    """), {"status": new_status, "note": payload.admin_note.strip(), "admin_id": admin.id, "now": now, "id": enrollment_id})
    db.commit()
    row = db.execute(text("""
        SELECT id, user_id, course_id, status, payment_reference, admin_note,
               reviewed_by_user_id, payment_verified_at, created_at, updated_at
        FROM academy_enrollments WHERE id = :id
    """), {"id": enrollment_id}).first()
    return _course(row)
