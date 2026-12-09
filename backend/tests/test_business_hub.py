from contextlib import contextmanager

from fastapi.testclient import TestClient

from app.db import get_db
from app.models import AcademyCourse, User
from app.seller_legal_models import SellerLegalProfile


def register(client: TestClient, email: str) -> str:
    response = client.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": "UMKM Test", "password": "strong-password-123"},
    )
    assert response.status_code == 201, response.text
    return response.json()["access_token"]


@contextmanager
def db_session(client: TestClient):
    generator = client.app.dependency_overrides[get_db]()
    db = next(generator)
    try:
        yield db
    finally:
        generator.close()


def set_role(client: TestClient, email: str, role: str) -> None:
    with db_session(client) as db:
        user = db.query(User).filter(User.email == email).one()
        user.role = role
        db.commit()


def seed_course(client: TestClient) -> AcademyCourse:
    with db_session(client) as db:
        course = AcademyCourse(
            slug="umkm-siap-b2b-test",
            title="UMKM Siap Masuk Pasar B2B",
            description="Materi uji untuk profil usaha, legalitas, kapasitas, katalog dan penawaran B2B.",
            category="b2b",
            level="beginner",
            duration_hours=6,
            price_idr=149000,
            is_published=True,
        )
        db.add(course)
        db.commit()
        db.refresh(course)
        return course


def test_academy_course_catalog_is_public(client: TestClient):
    seed_course(client)
    response = client.get("/api/v1/academy/courses")
    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["slug"] == "umkm-siap-b2b-test"


def test_academy_enrollment_requires_authentication(client: TestClient):
    response = client.post("/api/v1/academy/courses/1/enroll")
    assert response.status_code == 401


def test_academy_enrollment_payment_and_admin_activation_flow(client: TestClient):
    course = seed_course(client)
    student_email = "academy-student@example.com"
    student_token = register(client, student_email)
    student_headers = {"Authorization": f"Bearer {student_token}"}

    enrolled = client.post(
        f"/api/v1/academy/courses/{course.id}/enroll",
        headers=student_headers,
    )
    assert enrolled.status_code == 201, enrolled.text
    enrollment = enrolled.json()
    assert enrollment["status"] == "pending_payment"
    assert enrollment["student_email"] == student_email
    assert enrollment["student_name"] == "UMKM Test"

    duplicate = client.post(
        f"/api/v1/academy/courses/{course.id}/enroll",
        headers=student_headers,
    )
    assert duplicate.status_code == 409

    submitted = client.post(
        f"/api/v1/academy/enrollments/{enrollment['id']}/payment-reference",
        headers=student_headers,
        json={"payment_reference": "TRX-ACADEMY-0001"},
    )
    assert submitted.status_code == 200, submitted.text
    assert submitted.json()["status"] == "pending_review"

    forbidden = client.get(
        "/api/v1/admin/academy/enrollments",
        headers=student_headers,
    )
    assert forbidden.status_code == 403

    admin_email = "academy-admin@example.com"
    admin_token = register(client, admin_email)
    set_role(client, admin_email, "admin")
    admin_headers = {"Authorization": f"Bearer {admin_token}"}

    queue = client.get("/api/v1/admin/academy/enrollments", headers=admin_headers)
    assert queue.status_code == 200, queue.text
    assert queue.json()[0]["student_email"] == student_email

    activated = client.post(
        f"/api/v1/admin/academy/enrollments/{enrollment['id']}/activate",
        headers=admin_headers,
        json={"note": "Pembayaran telah diperiksa"},
    )
    assert activated.status_code == 200, activated.text
    assert activated.json()["status"] == "active"

    mine = client.get("/api/v1/academy/enrollments/me", headers=student_headers)
    assert mine.status_code == 200
    assert mine.json()[0]["status"] == "active"


def test_b2b_partner_requires_seller_role_and_verified_nib(client: TestClient):
    token = register(client, "b2b-buyer@example.com")
    response = client.post(
        "/api/v1/b2b/partner-applications",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "business_name": "UMKM Contoh",
            "partner_type": "supplier",
            "product_categories": "Makanan ringan",
            "monthly_capacity_units": 500,
            "minimum_order_quantity": 20,
            "service_area": "Bandung Raya",
            "business_description": "Produsen makanan ringan lokal",
        },
    )
    assert response.status_code == 403


def test_b2b_partner_application_requires_verified_legal_profile_and_admin_approval(client: TestClient):
    seller_email = "b2b-seller@example.com"
    seller_token = register(client, seller_email)
    set_role(client, seller_email, "seller")
    seller_headers = {"Authorization": f"Bearer {seller_token}"}
    payload = {
        "business_name": "Produsen Camilan Bandung",
        "partner_type": "supplier",
        "product_categories": "Makanan ringan",
        "monthly_capacity_units": 1200,
        "minimum_order_quantity": 50,
        "service_area": "Bandung Raya",
        "business_description": "Produsen camilan untuk jaringan grosir dan retail.",
    }

    missing_legal = client.post(
        "/api/v1/b2b/partner-applications",
        headers=seller_headers,
        json=payload,
    )
    assert missing_legal.status_code == 403

    with db_session(client) as db:
        seller = db.query(User).filter(User.email == seller_email).one()
        legal = SellerLegalProfile(
            user_id=seller.id,
            nib_number="1234567890123",
            business_entity_type="perorangan",
            kbli_code="10710",
            business_address="Bandung, Jawa Barat",
            legal_status="verified",
        )
        db.add(legal)
        db.commit()

    submitted = client.post(
        "/api/v1/b2b/partner-applications",
        headers=seller_headers,
        json=payload,
    )
    assert submitted.status_code == 201, submitted.text
    application = submitted.json()
    assert application["status"] == "pending_review"
    assert application["nib_number"] == "1234567890123"
    assert application["contact_email"] == seller_email

    admin_email = "b2b-admin@example.com"
    admin_token = register(client, admin_email)
    set_role(client, admin_email, "admin")
    admin_headers = {"Authorization": f"Bearer {admin_token}"}

    queue = client.get("/api/v1/admin/b2b/partner-applications", headers=admin_headers)
    assert queue.status_code == 200, queue.text
    assert queue.json()[0]["business_address"] == "Bandung, Jawa Barat"

    approved = client.post(
        f"/api/v1/admin/b2b/partner-applications/{application['id']}/approve",
        headers=admin_headers,
        json={"note": "Dokumen dan profil usaha telah diperiksa"},
    )
    assert approved.status_code == 200, approved.text
    assert approved.json()["status"] == "approved"

    public_directory = client.get("/api/v1/b2b/partners")
    assert public_directory.status_code == 200
    assert len(public_directory.json()) == 1
    assert public_directory.json()[0]["business_name"] == payload["business_name"]
    assert "nib_number" not in public_directory.json()[0]


def test_public_b2b_directory_only_returns_approved_partners(client: TestClient):
    response = client.get("/api/v1/b2b/partners")
    assert response.status_code == 200
    assert response.json() == []
