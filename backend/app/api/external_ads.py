from datetime import date, datetime, timedelta, timezone
from urllib.parse import urlparse

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db import get_db
from app.dependencies import get_current_user
from app.models import AdSlot, User
from app.external_ad_models import ExternalAdRequest

router = APIRouter(tags=["external advertising"])
EXTERNAL_PLACEMENTS = ("external_homepage", "external_category", "external_campaign")

DEFAULT_EXTERNAL_SLOTS = (
    ("external_homepage_banner", "Banner Utama Beranda", "external_homepage", "Banner utama untuk brand/perusahaan pihak ketiga di halaman depan RAMEIN.", 0, 1),
    ("external_homepage_strip", "Banner Strip Beranda", "external_homepage", "Slot banner horizontal di area pilihan dan rekomendasi halaman depan.", 0, 2),
    ("external_category_banner", "Banner Halaman Kategori", "external_category", "Materi iklan brand pada halaman kategori produk.", 0, 2),
    ("external_campaign_feature", "Area Kampanye Sponsor", "external_campaign", "Penempatan sponsor untuk kampanye tematik dan promosi khusus RAMEIN.", 0, 3),
)


def ensure_external_slots(db: Session) -> None:
    existing = set(db.scalars(select(AdSlot.code)).all())
    created = False
    for code, name, placement, description, price, capacity in DEFAULT_EXTERNAL_SLOTS:
        if code in existing:
            continue
        db.add(AdSlot(code=code, name=name, placement=placement, description=description,
                      daily_price_idr=price, max_active_campaigns=capacity, is_active=True))
        created = True
    if created:
        db.commit()


def safe_https_url(value: object) -> str:
    url = str(value or "").strip()
    parsed = urlparse(url)
    if len(url) > 1000 or parsed.scheme != "https" or not parsed.netloc or parsed.username or parsed.password:
        raise HTTPException(status_code=422, detail="Tautan materi dan tujuan harus berupa URL HTTPS yang valid")
    return url


def payload(row: ExternalAdRequest, slot: AdSlot) -> dict:
    return {
        "id": row.id, "slot_id": row.slot_id, "slot_name": slot.name, "placement": slot.placement,
        "company_name": row.company_name, "contact_name": row.contact_name, "email": row.email,
        "phone": row.phone, "campaign_title": row.campaign_title, "objective": row.objective,
        "creative_url": row.creative_url, "target_url": row.target_url,
        "start_date": row.start_date.isoformat(), "end_date": row.end_date.isoformat(),
        "quoted_price_idr": row.quoted_price_idr, "status": row.status,
        "payment_confirmed": row.payment_confirmed, "admin_note": row.admin_note,
        "impressions": row.impressions, "clicks": row.clicks, "created_at": row.created_at.isoformat(),
    }


@router.get("/external-ad-slots")
def public_external_slots(db: Session = Depends(get_db)):
    ensure_external_slots(db)
    slots = db.scalars(select(AdSlot).where(AdSlot.is_active.is_(True), AdSlot.placement.in_(EXTERNAL_PLACEMENTS)).order_by(AdSlot.id)).all()
    return [{"id": s.id, "code": s.code, "name": s.name, "placement": s.placement, "description": s.description,
             "daily_price_idr": s.daily_price_idr, "max_active_campaigns": s.max_active_campaigns} for s in slots]


@router.post("/external-ad-requests", status_code=201)
def create_external_request(data: dict, db: Session = Depends(get_db)):
    try:
        slot_id = int(data.get("slot_id"))
        start = date.fromisoformat(str(data.get("start_date")))
        end = date.fromisoformat(str(data.get("end_date")))
    except (TypeError, ValueError):
        raise HTTPException(status_code=422, detail="Slot dan tanggal kampanye wajib diisi dengan benar")
    slot = db.get(AdSlot, slot_id)
    if slot is None or not slot.is_active or slot.placement not in EXTERNAL_PLACEMENTS:
        raise HTTPException(status_code=404, detail="Slot iklan tidak tersedia")
    if start < date.today() or end < start or (end - start).days > 90:
        raise HTTPException(status_code=422, detail="Periode harus dimulai hari ini atau setelahnya dan maksimal 90 hari")
    company = str(data.get("company_name", "")).strip()
    contact = str(data.get("contact_name", "")).strip()
    email = str(data.get("email", "")).strip().lower()
    phone = str(data.get("phone", "")).strip()
    title = str(data.get("campaign_title", "")).strip()
    objective = str(data.get("objective", "")).strip()
    if not company or len(company) > 160 or not contact or len(contact) > 120 or not title or len(title) > 160 or not phone or len(phone) > 30 or "@" not in email or len(email) > 254 or len(objective) > 2000:
        raise HTTPException(status_code=422, detail="Periksa kembali identitas perusahaan, kontak, email, dan nama kampanye")
    recent = db.scalar(select(func.count(ExternalAdRequest.id)).where(ExternalAdRequest.email == email, ExternalAdRequest.created_at >= datetime.now(timezone.utc) - timedelta(days=1))) or 0
    if recent >= 5:
        raise HTTPException(status_code=429, detail="Batas pengajuan harian untuk email ini tercapai. Hubungi tim RAMEIN.")
    creative = safe_https_url(data.get("creative_url"))
    target = safe_https_url(data.get("target_url"))
    days = (end - start).days + 1
    quote = days * slot.daily_price_idr
    overlap = db.scalar(select(func.count(ExternalAdRequest.id)).where(
        ExternalAdRequest.slot_id == slot.id,
        ExternalAdRequest.status.in_(["pending_review", "approved"]),
        ExternalAdRequest.start_date <= end, ExternalAdRequest.end_date >= start,
    )) or 0
    if overlap >= slot.max_active_campaigns:
        raise HTTPException(status_code=409, detail="Kapasitas slot untuk periode tersebut penuh")
    row = ExternalAdRequest(slot_id=slot.id, company_name=company, contact_name=contact, email=email,
        phone=phone, campaign_title=title, objective=objective, creative_url=creative, target_url=target,
        start_date=start, end_date=end, quoted_price_idr=quote, status="pending_review")
    db.add(row)
    db.commit()
    db.refresh(row)
    return {"id": row.id, "status": row.status, "quoted_price_idr": row.quoted_price_idr,
            "message": "Permohonan diterima. Tim RAMEIN akan menghubungi Anda untuk verifikasi materi dan pembayaran."}


@router.get("/external-ads")
def live_external_ads(placement: str = "external_homepage", db: Session = Depends(get_db)):
    if placement not in EXTERNAL_PLACEMENTS:
        raise HTTPException(status_code=422, detail="Penempatan iklan tidak valid")
    today = date.today()
    rows = db.execute(select(ExternalAdRequest, AdSlot).join(AdSlot, ExternalAdRequest.slot_id == AdSlot.id).where(
        ExternalAdRequest.status == "approved", ExternalAdRequest.payment_confirmed.is_(True),
        ExternalAdRequest.start_date <= today, ExternalAdRequest.end_date >= today,
        AdSlot.is_active.is_(True), AdSlot.placement == placement,
    ).order_by(ExternalAdRequest.created_at.desc()).limit(8)).all()
    result = []
    for ad, slot in rows:
        ad.impressions += 1
        result.append({"id": ad.id, "title": ad.campaign_title, "company_name": ad.company_name,
                       "creative_url": ad.creative_url, "target_url": ad.target_url, "slot_name": slot.name})
    if result:
        db.commit()
    return result


@router.post("/external-ads/{request_id}/click")
def click_external_ad(request_id: int, db: Session = Depends(get_db)):
    row = db.get(ExternalAdRequest, request_id)
    today = date.today()
    if row is None or row.status != "approved" or not row.payment_confirmed or row.start_date > today or row.end_date < today:
        raise HTTPException(status_code=404, detail="Iklan tidak sedang tayang")
    row.clicks += 1
    db.commit()
    return {"recorded": True}


@router.get("/admin/external-ad-slots")
def admin_external_slots(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Administrator access is required")
    ensure_external_slots(db)
    slots = db.scalars(select(AdSlot).where(AdSlot.placement.in_(EXTERNAL_PLACEMENTS)).order_by(AdSlot.id)).all()
    return [{"id": s.id, "code": s.code, "name": s.name, "placement": s.placement,
             "description": s.description, "daily_price_idr": s.daily_price_idr,
             "max_active_campaigns": s.max_active_campaigns, "is_active": s.is_active} for s in slots]


@router.patch("/admin/external-ad-slots/{slot_id}")
def update_external_slot(slot_id: int, data: dict, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Administrator access is required")
    slot = db.get(AdSlot, slot_id)
    if slot is None or slot.placement not in EXTERNAL_PLACEMENTS:
        raise HTTPException(status_code=404, detail="Slot iklan tidak ditemukan")
    try:
        price = int(data.get("daily_price_idr", slot.daily_price_idr))
        capacity = int(data.get("max_active_campaigns", slot.max_active_campaigns))
    except (TypeError, ValueError):
        raise HTTPException(status_code=422, detail="Tarif dan kapasitas harus berupa angka bulat")
    if price < 0 or price > 1000000000 or capacity < 1 or capacity > 100:
        raise HTTPException(status_code=422, detail="Tarif harus 0–1 miliar dan kapasitas 1–100")
    if "is_active" in data and not isinstance(data["is_active"], bool):
        raise HTTPException(status_code=422, detail="Status aktif harus boolean")
    slot.daily_price_idr = price
    slot.max_active_campaigns = capacity
    if "is_active" in data:
        slot.is_active = data["is_active"]
    db.commit()
    db.refresh(slot)
    return {"id": slot.id, "code": slot.code, "name": slot.name, "placement": slot.placement,
            "description": slot.description, "daily_price_idr": slot.daily_price_idr,
            "max_active_campaigns": slot.max_active_campaigns, "is_active": slot.is_active}


@router.get("/admin/external-ad-requests")
def admin_external_requests(status_filter: str = "all", current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Administrator access is required")
    query = select(ExternalAdRequest).order_by(ExternalAdRequest.created_at.desc())
    if status_filter != "all":
        if status_filter not in {"pending_review", "approved", "rejected"}:
            raise HTTPException(status_code=422, detail="Filter status tidak valid")
        query = query.where(ExternalAdRequest.status == status_filter)
    rows = db.scalars(query).all()
    return [payload(row, db.get(AdSlot, row.slot_id)) for row in rows]


@router.post("/admin/external-ad-requests/{request_id}/review")
def review_external_request(request_id: int, data: dict, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Administrator access is required")
    row = db.get(ExternalAdRequest, request_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Permohonan iklan tidak ditemukan")
    action = data.get("action")
    if action not in {"approve", "reject"}:
        raise HTTPException(status_code=422, detail="Aksi harus approve atau reject")
    slot = db.get(AdSlot, row.slot_id)
    if action == "approve":
        today = date.today()
        overlap = db.scalar(select(func.count(ExternalAdRequest.id)).where(
            ExternalAdRequest.id != row.id, ExternalAdRequest.slot_id == row.slot_id,
            ExternalAdRequest.status == "approved", ExternalAdRequest.start_date <= row.end_date,
            ExternalAdRequest.end_date >= row.start_date,
        )) or 0
        if not slot or not slot.is_active or overlap >= slot.max_active_campaigns:
            raise HTTPException(status_code=409, detail="Kapasitas slot sudah tidak tersedia")
        if row.quoted_price_idr <= 0:
            duration = (row.end_date - row.start_date).days + 1
            calculated_quote = duration * slot.daily_price_idr
            if calculated_quote <= 0:
                raise HTTPException(status_code=422, detail="Tetapkan tarif harian slot sebelum menyetujui iklan ini")
            row.quoted_price_idr = calculated_quote
        row.status = "approved"
    else:
        row.status = "rejected"
    if "payment_confirmed" in data:
        row.payment_confirmed = bool(data["payment_confirmed"])
    row.admin_note = str(data.get("note", "")).strip()[:500]
    db.commit()
    db.refresh(row)
    return payload(row, slot)
