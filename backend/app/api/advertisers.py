import hashlib
import hmac
import secrets
from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation
from urllib.parse import urlparse

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db import get_db
from app.dependencies import get_current_user
from app.models import AdCampaign, AdSlot, User
from app.ad_monetization_models import AdvertiserCampaign, AdvertiserProfile
from app.marketplace_ledger_models import MarketplaceLedgerEntry
from app.refund_models import MarketplaceLedgerAdjustment
from app.affiliate_models import AffiliateCommission

router = APIRouter(tags=["advertiser monetization"])


def _https_url(value: str, field: str) -> str:
    parsed = urlparse(value)
    if parsed.scheme != "https" or not parsed.netloc:
        raise HTTPException(status_code=422, detail=f"{field} must be a valid HTTPS URL")
    return value


def _profile_payload(profile):
    return {"id": profile.id, "business_name": profile.business_name, "contact_name": profile.contact_name,
            "phone": profile.phone, "website_url": profile.website_url, "tax_number": profile.tax_number,
            "status": profile.status}


def _campaign_payload(campaign, slot=None):
    return {"id": campaign.id, "title": campaign.title, "slot_id": campaign.slot_id,
            "slot_name": slot.name if slot else None, "placement": slot.placement if slot else None,
            "creative_url": campaign.creative_url, "destination_url": campaign.destination_url,
            "start_date": campaign.start_date.isoformat(), "end_date": campaign.end_date.isoformat(),
            "budget_idr": campaign.budget_idr, "payment_order_id": campaign.payment_order_id,
            "payment_status": campaign.payment_status, "status": campaign.status,
            "admin_note": campaign.admin_note, "impressions": campaign.impressions, "clicks": campaign.clicks}


@router.get("/advertiser/profile")
def get_advertiser_profile(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    profile = db.scalar(select(AdvertiserProfile).where(AdvertiserProfile.user_id == user.id))
    return _profile_payload(profile) if profile else None


@router.post("/advertiser/profile", status_code=201)
def create_advertiser_profile(payload: dict, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    existing = db.scalar(select(AdvertiserProfile).where(AdvertiserProfile.user_id == user.id))
    if existing:
        raise HTTPException(status_code=409, detail="Advertiser profile already exists")
    business = str(payload.get("business_name", "")).strip()
    contact = str(payload.get("contact_name", "")).strip()
    phone = str(payload.get("phone", "")).strip()
    website = str(payload.get("website_url", "")).strip()
    tax_number = str(payload.get("tax_number", "")).strip()
    if not business or len(business) > 160 or not contact or len(contact) > 120 or len(phone) < 8 or len(phone) > 30:
        raise HTTPException(status_code=422, detail="Business name, contact name, and valid phone are required")
    if website:
        _https_url(website, "website_url")
    profile = AdvertiserProfile(user_id=user.id, business_name=business, contact_name=contact,
                                phone=phone, website_url=website, tax_number=tax_number)
    db.add(profile)
    db.commit()
    db.refresh(profile)
    return _profile_payload(profile)


@router.get("/advertiser/ad-campaigns")
def advertiser_campaigns(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(AdvertiserCampaign).where(
        AdvertiserCampaign.advertiser_user_id == user.id
    ).order_by(AdvertiserCampaign.created_at.desc())).all()
    return [_campaign_payload(row, db.get(AdSlot, row.slot_id)) for row in rows]


@router.post("/advertiser/ad-campaigns", status_code=201)
def create_advertiser_campaign(payload: dict, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    profile = db.scalar(select(AdvertiserProfile).where(AdvertiserProfile.user_id == user.id))
    if profile is None or profile.status != "approved":
        raise HTTPException(status_code=403, detail="Advertiser profile must be approved before booking a campaign")
    try:
        slot_id = int(payload.get("slot_id"))
        start = date.fromisoformat(str(payload.get("start_date")))
        end = date.fromisoformat(str(payload.get("end_date")))
        title = str(payload.get("title", "")).strip()
        creative = _https_url(str(payload.get("creative_url", "")).strip(), "creative_url")
        destination = _https_url(str(payload.get("destination_url", "")).strip(), "destination_url")
    except (TypeError, ValueError):
        raise HTTPException(status_code=422, detail="Campaign data is invalid")
    if not title or len(title) > 160 or start < date.today() or end < start or (end - start).days > 90:
        raise HTTPException(status_code=422, detail="Check campaign title and dates (maximum 90 days)")
    slot = db.get(AdSlot, slot_id)
    if slot is None or not slot.is_active:
        raise HTTPException(status_code=404, detail="Advertising slot is unavailable")
    days = (end - start).days + 1
    amount = days * slot.daily_price_idr
    occupied_external = db.scalar(select(func.count()).select_from(AdvertiserCampaign).where(
        AdvertiserCampaign.slot_id == slot.id,
        AdvertiserCampaign.status.in_(["pending_payment", "pending_review", "approved"]),
        AdvertiserCampaign.start_date <= end,
        AdvertiserCampaign.end_date >= start,
    )) or 0
    occupied_seller = db.scalar(select(func.count()).select_from(AdCampaign).where(
        AdCampaign.slot_id == slot.id,
        AdCampaign.status.in_(["pending_review", "approved"]),
        AdCampaign.start_date <= end,
        AdCampaign.end_date >= start,
    )) or 0
    if occupied_external + occupied_seller >= slot.max_active_campaigns:
        raise HTTPException(status_code=409, detail="Advertising slot is full for the selected dates")
    if amount < 1:
        raise HTTPException(status_code=409, detail="This slot is currently a free pilot slot; external paid booking is not enabled")
    order_id = f"RAD-{secrets.token_hex(12)}"
    campaign = AdvertiserCampaign(advertiser_user_id=user.id, slot_id=slot.id, title=title,
        creative_url=creative, destination_url=destination, start_date=start, end_date=end,
        budget_idr=amount, payment_order_id=order_id)
    db.add(campaign)
    db.commit()
    db.refresh(campaign)
    return _campaign_payload(campaign, slot)


@router.post("/advertiser/ad-campaigns/{campaign_id}/payment-gateway")
async def create_advertiser_payment(campaign_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    campaign = db.scalar(select(AdvertiserCampaign).where(
        AdvertiserCampaign.id == campaign_id, AdvertiserCampaign.advertiser_user_id == user.id))
    if campaign is None:
        raise HTTPException(status_code=404, detail="Campaign not found")
    if campaign.payment_status != "unpaid" or campaign.status != "pending_payment":
        raise HTTPException(status_code=409, detail="Campaign is not awaiting payment")
    if not settings.midtrans_server_key:
        raise HTTPException(status_code=503, detail="Payment gateway belum dikonfigurasi")
    profile = db.scalar(select(AdvertiserProfile).where(AdvertiserProfile.user_id == user.id))
    payload = {"transaction_details": {"order_id": campaign.payment_order_id, "gross_amount": campaign.budget_idr},
        "enabled_payments": ["qris", "gopay", "shopeepay", "bank_transfer"],
        "customer_details": {"first_name": (profile.contact_name if profile else user.full_name)[:50],
                             "email": user.email, "phone": profile.phone if profile else user.phone},
        "callbacks": {"finish": settings.payment_finish_url},
        "expiry": {"unit": "minutes", "duration": 60}}
    base = "https://app.midtrans.com" if settings.midtrans_is_production else "https://app.sandbox.midtrans.com"
    try:
        async with httpx.AsyncClient(timeout=20.0) as client:
            response = await client.post(f"{base}/snap/v1/transactions", json=payload,
                auth=(settings.midtrans_server_key, ""),
                headers={"Accept": "application/json", "Content-Type": "application/json"})
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail="Tidak dapat menghubungi payment gateway") from exc
    if response.status_code >= 400:
        raise HTTPException(status_code=502, detail="Payment gateway menolak sesi pembayaran")
    data = response.json()
    if not data.get("token") or not data.get("redirect_url"):
        raise HTTPException(status_code=502, detail="Respons payment gateway tidak lengkap")
    return {"campaign_id": campaign.id, "order_id": campaign.payment_order_id,
            "snap_token": data["token"], "redirect_url": data["redirect_url"],
            "environment": "production" if settings.midtrans_is_production else "sandbox"}


@router.post("/payments/advertiser/midtrans/notification")
async def advertiser_midtrans_notification(request: Request, db: Session = Depends(get_db)):
    try:
        payload = await request.json()
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Invalid JSON") from exc
    if not isinstance(payload, dict) or not settings.midtrans_server_key:
        raise HTTPException(status_code=401, detail="Invalid payment notification")
    order_id = str(payload.get("order_id", ""))
    status_code = str(payload.get("status_code", ""))
    gross_amount = str(payload.get("gross_amount", ""))
    supplied = str(payload.get("signature_key", ""))
    expected = hashlib.sha512(f"{order_id}{status_code}{gross_amount}{settings.midtrans_server_key}".encode()).hexdigest()
    if not all((order_id, status_code, gross_amount, supplied)) or not hmac.compare_digest(expected, supplied):
        raise HTTPException(status_code=401, detail="Invalid payment notification signature")
    campaign = db.scalar(select(AdvertiserCampaign).where(AdvertiserCampaign.payment_order_id == order_id))
    if campaign is None:
        raise HTTPException(status_code=404, detail="Advertiser campaign not found")
    try:
        amount = Decimal(gross_amount)
    except (InvalidOperation, TypeError, ValueError):
        raise HTTPException(status_code=422, detail="Invalid payment amount")
    if not amount.is_finite() or amount != Decimal(campaign.budget_idr):
        raise HTTPException(status_code=409, detail="Payment amount mismatch")
    state = str(payload.get("transaction_status", "")).lower()
    fraud = str(payload.get("fraud_status", "")).lower()
    if state in {"settlement", "capture"} and (state == "settlement" or fraud == "accept"):
        if campaign.payment_status == "unpaid":
            campaign.payment_status = "paid"
            campaign.status = "pending_review"
            campaign.paid_at = datetime.now(timezone.utc)
            db.commit()
    elif state in {"expire", "cancel", "deny"} and campaign.payment_status == "unpaid":
        campaign.payment_status = "failed"
        campaign.status = "payment_failed"
        db.commit()
    return {"status": "ok"}


@router.get("/admin/advertiser-campaigns")
def admin_advertiser_campaigns(status_filter: str = "all", user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if user.role != "admin":
        raise HTTPException(status_code=403, detail="Administrator access is required")
    query = select(AdvertiserCampaign).order_by(AdvertiserCampaign.created_at.desc())
    if status_filter != "all":
        allowed = {"pending_payment", "pending_review", "approved", "rejected", "paused", "payment_failed"}
        if status_filter not in allowed:
            raise HTTPException(status_code=422, detail="Invalid campaign status")
        query = query.where(AdvertiserCampaign.status == status_filter)
    rows = db.scalars(query).all()
    return [_campaign_payload(row, db.get(AdSlot, row.slot_id)) for row in rows]


@router.get("/advertiser/ads")
def public_advertiser_ads(placement: str = "homepage", limit: int = 6, db: Session = Depends(get_db)):
    if placement not in {"homepage", "category", "game"} or limit < 1 or limit > 12:
        raise HTTPException(status_code=422, detail="Invalid advertising placement or limit")
    today = date.today()
    rows = db.execute(select(AdvertiserCampaign, AdSlot).join(
        AdSlot, AdvertiserCampaign.slot_id == AdSlot.id
    ).where(
        AdvertiserCampaign.status == "approved",
        AdvertiserCampaign.payment_status == "paid",
        AdSlot.is_active.is_(True),
        AdSlot.placement == placement,
        AdvertiserCampaign.start_date <= today,
        AdvertiserCampaign.end_date >= today,
    ).order_by(AdvertiserCampaign.created_at.desc()).limit(limit)).all()
    result = []
    for campaign, slot in rows:
        campaign.impressions += 1
        result.append({"id": campaign.id, "title": campaign.title, "creative_url": campaign.creative_url,
                       "slot_name": slot.name, "placement": slot.placement})
    if result:
        db.commit()
    return result


@router.post("/advertiser/ads/{campaign_id}/click")
def public_advertiser_ad_click(campaign_id: int, db: Session = Depends(get_db)):
    campaign = db.get(AdvertiserCampaign, campaign_id)
    today = date.today()
    if campaign is None or campaign.status != "approved" or campaign.payment_status != "paid" or campaign.start_date > today or campaign.end_date < today:
        raise HTTPException(status_code=404, detail="Sponsored campaign is not live")
    campaign.clicks += 1
    db.commit()
    return {"recorded": True, "destination_url": campaign.destination_url}


@router.get("/admin/advertiser-profiles")
def admin_advertiser_profiles(status_filter: str = "pending_review", user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if user.role != "admin":
        raise HTTPException(status_code=403, detail="Administrator access is required")
    query = select(AdvertiserProfile).order_by(AdvertiserProfile.created_at.desc())
    if status_filter != "all":
        if status_filter not in {"pending_review", "approved", "rejected"}:
            raise HTTPException(status_code=422, detail="Invalid advertiser profile status")
        query = query.where(AdvertiserProfile.status == status_filter)
    return [_profile_payload(row) for row in db.scalars(query).all()]


@router.post("/admin/advertiser-profiles/{profile_id}/review")
def review_advertiser_profile(profile_id: int, payload: dict, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if user.role != "admin":
        raise HTTPException(status_code=403, detail="Administrator access is required")
    profile = db.get(AdvertiserProfile, profile_id)
    if profile is None:
        raise HTTPException(status_code=404, detail="Advertiser profile not found")
    action = payload.get("action")
    if action not in {"approve", "reject"}:
        raise HTTPException(status_code=422, detail="Action must be approve or reject")
    profile.status = "approved" if action == "approve" else "rejected"
    db.commit()
    return _profile_payload(profile)


@router.post("/admin/advertiser-campaigns/{campaign_id}/review")
def review_advertiser_campaign(campaign_id: int, payload: dict, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if user.role != "admin":
        raise HTTPException(status_code=403, detail="Administrator access is required")
    campaign = db.get(AdvertiserCampaign, campaign_id)
    if campaign is None:
        raise HTTPException(status_code=404, detail="Campaign not found")
    action = payload.get("action")
    if action not in {"approve", "reject", "pause"}:
        raise HTTPException(status_code=422, detail="Action must be approve, reject, or pause")
    if campaign.payment_status != "paid":
        raise HTTPException(status_code=409, detail="Campaign must be paid before approval")
    if action == "approve":
        slot = db.get(AdSlot, campaign.slot_id)
        external_overlap = db.scalar(select(func.count()).select_from(AdvertiserCampaign).where(
            AdvertiserCampaign.id != campaign.id,
            AdvertiserCampaign.slot_id == campaign.slot_id,
            AdvertiserCampaign.status.in_(["pending_review", "approved"]),
            AdvertiserCampaign.start_date <= campaign.end_date,
            AdvertiserCampaign.end_date >= campaign.start_date,
        )) or 0
        seller_overlap = db.scalar(select(func.count()).select_from(AdCampaign).where(
            AdCampaign.slot_id == campaign.slot_id,
            AdCampaign.status.in_(["pending_review", "approved"]),
            AdCampaign.start_date <= campaign.end_date,
            AdCampaign.end_date >= campaign.start_date,
        )) or 0
        if slot is None or not slot.is_active or external_overlap + seller_overlap >= slot.max_active_campaigns:
            raise HTTPException(status_code=409, detail="Advertising slot capacity is no longer available")
    campaign.status = {"approve": "approved", "reject": "rejected", "pause": "paused"}[action]
    campaign.admin_note = str(payload.get("note", "")).strip()[:500]
    db.commit()
    return _campaign_payload(campaign, db.get(AdSlot, campaign.slot_id))


@router.get("/admin/advertising-revenue")
def advertising_revenue(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if user.role != "admin":
        raise HTTPException(status_code=403, detail="Administrator access is required")
    paid = db.scalar(select(func.coalesce(func.sum(AdvertiserCampaign.budget_idr), 0)).where(
        AdvertiserCampaign.payment_status == "paid")) or 0
    pending = db.scalar(select(func.coalesce(func.sum(AdvertiserCampaign.budget_idr), 0)).where(
        AdvertiserCampaign.payment_status == "unpaid")) or 0
    return {"advertiser_revenue_paid_idr": int(paid), "advertiser_revenue_pending_idr": int(pending),
            "paid_campaigns": db.scalar(select(func.count(AdvertiserCampaign.id)).where(AdvertiserCampaign.payment_status == "paid")) or 0,
            "active_campaigns": db.scalar(select(func.count(AdvertiserCampaign.id)).where(AdvertiserCampaign.status == "approved")) or 0}


@router.get("/admin/revenue-overview")
def admin_revenue_overview(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Report only recorded platform revenue and separately identify affiliate payout obligations."""
    if user.role != "admin":
        raise HTTPException(status_code=403, detail="Administrator access is required")

    marketplace_fee_gross = db.scalar(select(func.coalesce(func.sum(MarketplaceLedgerEntry.marketplace_fee_idr), 0))) or 0
    marketplace_fee_reversals = db.scalar(select(func.coalesce(func.sum(MarketplaceLedgerAdjustment.fee_reversal_idr), 0))) or 0
    marketplace_fee_net = int(marketplace_fee_gross + marketplace_fee_reversals)

    advertiser_paid = db.scalar(select(func.coalesce(func.sum(AdvertiserCampaign.budget_idr), 0)).where(
        AdvertiserCampaign.payment_status == "paid"
    )) or 0
    advertiser_pending = db.scalar(select(func.coalesce(func.sum(AdvertiserCampaign.budget_idr), 0)).where(
        AdvertiserCampaign.payment_status == "unpaid"
    )) or 0

    affiliate_payable = db.scalar(select(func.coalesce(func.sum(AffiliateCommission.commission_amount_idr), 0)).where(
        AffiliateCommission.status.in_(["pending_delivery", "payable"])
    )) or 0
    affiliate_reversed = db.scalar(select(func.coalesce(func.sum(AffiliateCommission.commission_amount_idr), 0)).where(
        AffiliateCommission.status == "reversed"
    )) or 0

    recorded_revenue = marketplace_fee_net + int(advertiser_paid)
    return {
        "currency": "IDR",
        "recorded_revenue_idr": recorded_revenue,
        "revenue_streams": {
            "marketplace_fee_gross_idr": int(marketplace_fee_gross),
            "marketplace_fee_refunds_idr": int(marketplace_fee_reversals),
            "marketplace_fee_net_idr": marketplace_fee_net,
            "external_advertising_paid_idr": int(advertiser_paid),
        },
        "pending_cash_in": {
            "external_advertising_unpaid_idr": int(advertiser_pending),
        },
        "affiliate_costs": {
            "commission_payable_idr": int(affiliate_payable),
            "commission_reversed_idr": int(affiliate_reversed),
        },
        "net_after_recorded_affiliate_obligations_idr": recorded_revenue - int(affiliate_payable),
        "not_included_yet": [
            "seller advertising revenue (seller paid-slot checkout is not enabled)",
            "B2B/service fees without a verified payment ledger",
            "reward sponsorship and other unrecorded income or expenses",
        ],
        "note": "Only verified marketplace ledger fees and paid advertiser campaigns are counted as revenue; affiliate commissions are shown separately as obligations, not double-counted as revenue.",
    }
