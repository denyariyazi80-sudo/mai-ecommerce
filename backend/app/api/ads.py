from datetime import date
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from app.db import get_db
from app.dependencies import get_current_user
from app.models import AdCampaign, AdSlot, Product, Store, User

router = APIRouter(tags=["marketplace advertising"])

def campaign_payload(c, slot=None, product=None):
    return {
        "id": c.id, "title": c.title, "product_id": c.product_id, "product_name": product.name if product else None,
        "product_slug": product.slug if product else None, "image_url": product.image_url if product else None,
        "price_idr": product.price_idr if product else None, "category_name": product.category_name if product else None,
        "slot_id": c.slot_id, "slot_name": slot.name if slot else None, "placement": slot.placement if slot else None,
        "start_date": c.start_date.isoformat(), "end_date": c.end_date.isoformat(), "budget_idr": c.budget_idr,
        "status": c.status, "admin_note": c.admin_note, "impressions": c.impressions, "clicks": c.clicks,
    }

@router.get("/ad-slots")
def list_active_ad_slots(db: Session = Depends(get_db)):
    rows = db.scalars(select(AdSlot).where(AdSlot.is_active.is_(True)).order_by(AdSlot.id)).all()
    return [{"id": s.id, "code": s.code, "name": s.name, "placement": s.placement, "description": s.description, "daily_price_idr": s.daily_price_idr, "max_active_campaigns": s.max_active_campaigns} for s in rows]

@router.get("/ads")
def list_live_ads(placement: str = Query(default="homepage", pattern="^(homepage|category|game)$"), category: str | None = None, limit: int = Query(default=8, ge=1, le=20), db: Session = Depends(get_db)):
    today = date.today()
    rows = db.execute(select(AdCampaign, AdSlot, Product).join(AdSlot, AdCampaign.slot_id == AdSlot.id).join(Product, AdCampaign.product_id == Product.id).join(Store, Product.store_id == Store.id).where(AdCampaign.status == "approved", AdSlot.is_active.is_(True), AdSlot.placement == placement, AdCampaign.start_date <= today, AdCampaign.end_date >= today, Product.status == "active", Product.stock_quantity > 0, Store.status == "active").order_by(AdCampaign.created_at.desc()).limit(limit)).all()
    if category:
        rows = [row for row in rows if row[2].category_name == category]
    results = []
    for campaign, slot, product in rows:
        campaign.impressions += 1
        results.append(campaign_payload(campaign, slot, product))
    if results:
        db.commit()
    return results

@router.post("/ads/{campaign_id}/click")
def record_ad_click(campaign_id: int, db: Session = Depends(get_db)):
    campaign = db.get(AdCampaign, campaign_id)
    if campaign is None or campaign.status != "approved":
        raise HTTPException(status_code=404, detail="Ad campaign not found")
    slot = db.get(AdSlot, campaign.slot_id)
    if slot is None or not slot.is_active or campaign.start_date > date.today() or campaign.end_date < date.today():
        raise HTTPException(status_code=404, detail="Ad campaign is not live")
    campaign.clicks += 1
    db.commit()
    return {"recorded": True}

@router.get("/seller/ad-campaigns")
def seller_campaigns(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if current_user.role != "seller":
        raise HTTPException(status_code=403, detail="Seller access is required")
    rows = db.scalars(select(AdCampaign).where(AdCampaign.seller_user_id == current_user.id).order_by(AdCampaign.created_at.desc())).all()
    return [campaign_payload(c, db.get(AdSlot, c.slot_id), db.get(Product, c.product_id)) for c in rows]

@router.post("/seller/ad-campaigns", status_code=201)
def create_seller_campaign(payload: dict, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if current_user.role != "seller":
        raise HTTPException(status_code=403, detail="Seller access is required")
    try:
        product_id = int(payload.get("product_id"))
        slot_id = int(payload.get("slot_id"))
        start = date.fromisoformat(str(payload.get("start_date")))
        end = date.fromisoformat(str(payload.get("end_date")))
        title = str(payload.get("title", "")).strip()
        budget = int(payload.get("budget_idr", 0))
    except (TypeError, ValueError):
        raise HTTPException(status_code=422, detail="Campaign data is invalid")
    if not title or len(title) > 160 or start < date.today() or end < start or (end - start).days > 90 or budget < 0:
        raise HTTPException(status_code=422, detail="Check title, campaign dates (maximum 90 days), and budget")
    store = db.scalar(select(Store).where(Store.owner_user_id == current_user.id, Store.status == "active"))
    product = db.get(Product, product_id)
    slot = db.get(AdSlot, slot_id)
    if store is None or product is None or product.store_id != store.id or product.status != "active" or product.stock_quantity < 1:
        raise HTTPException(status_code=404, detail="An active product from your active store is required")
    if slot is None or not slot.is_active:
        raise HTTPException(status_code=404, detail="Ad slot is not available")
    if slot.daily_price_idr > 0:
        raise HTTPException(status_code=409, detail="Paid seller advertising checkout is not enabled yet; use a free pilot slot or wait for seller billing activation")
    duration = (end - start).days + 1
    calculated = duration * slot.daily_price_idr
    if budget < calculated:
        raise HTTPException(status_code=422, detail=f"Minimum campaign budget is Rp{calculated}")
    overlap = db.scalar(select(func.count(AdCampaign.id)).where(AdCampaign.slot_id == slot.id, AdCampaign.status.in_(["pending_review", "approved"]), AdCampaign.start_date <= end, AdCampaign.end_date >= start)) or 0
    if overlap >= slot.max_active_campaigns:
        raise HTTPException(status_code=409, detail="Ad slot is full for the selected dates")
    campaign = AdCampaign(seller_user_id=current_user.id, product_id=product.id, slot_id=slot.id, title=title, start_date=start, end_date=end, budget_idr=budget, status="pending_review")
    db.add(campaign)
    db.commit()
    db.refresh(campaign)
    return campaign_payload(campaign, slot, product)

@router.get("/admin/ad-campaigns")
def admin_campaigns(status_filter: str = "all", current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Administrator access is required")
    query = select(AdCampaign).order_by(AdCampaign.created_at.desc())
    if status_filter != "all":
        if status_filter not in {"pending_review", "approved", "rejected", "paused"}:
            raise HTTPException(status_code=422, detail="Invalid campaign status")
        query = query.where(AdCampaign.status == status_filter)
    rows = db.scalars(query).all()
    return [campaign_payload(c, db.get(AdSlot, c.slot_id), db.get(Product, c.product_id)) for c in rows]

@router.post("/admin/ad-campaigns/{campaign_id}/review")
def review_campaign(campaign_id: int, payload: dict, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Administrator access is required")
    campaign = db.get(AdCampaign, campaign_id)
    if campaign is None:
        raise HTTPException(status_code=404, detail="Campaign not found")
    action = payload.get("action")
    if action not in {"approve", "reject", "pause"}:
        raise HTTPException(status_code=422, detail="Action must be approve, reject, or pause")
    if action == "approve":
        slot = db.get(AdSlot, campaign.slot_id)
        overlapping = db.scalar(select(func.count(AdCampaign.id)).where(AdCampaign.id != campaign.id, AdCampaign.slot_id == campaign.slot_id, AdCampaign.status.in_(["pending_review", "approved"]), AdCampaign.start_date <= campaign.end_date, AdCampaign.end_date >= campaign.start_date)) or 0
        if not slot or not slot.is_active or overlapping >= slot.max_active_campaigns:
            raise HTTPException(status_code=409, detail="Ad slot capacity is no longer available")
        campaign.status = "approved"
    else:
        campaign.status = "rejected" if action == "reject" else "paused"
    campaign.admin_note = str(payload.get("note", "")).strip()[:500]
    db.commit()
    db.refresh(campaign)
    return campaign_payload(campaign, db.get(AdSlot, campaign.slot_id), db.get(Product, campaign.product_id))

@router.get("/admin/ad-slots")
def admin_slots(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Administrator access is required")
    return [{"id": s.id, "code": s.code, "name": s.name, "placement": s.placement, "description": s.description, "daily_price_idr": s.daily_price_idr, "max_active_campaigns": s.max_active_campaigns, "is_active": s.is_active} for s in db.scalars(select(AdSlot).order_by(AdSlot.id)).all()]

@router.patch("/admin/ad-slots/{slot_id}")
def update_slot(slot_id: int, payload: dict, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Administrator access is required")
    slot = db.get(AdSlot, slot_id)
    if slot is None:
        raise HTTPException(status_code=404, detail="Ad slot not found")
    if "daily_price_idr" in payload:
        price = int(payload["daily_price_idr"])
        if price < 0:
            raise HTTPException(status_code=422, detail="Price cannot be negative")
        slot.daily_price_idr = price
    if "max_active_campaigns" in payload:
        capacity = int(payload["max_active_campaigns"])
        if capacity < 1 or capacity > 100:
            raise HTTPException(status_code=422, detail="Capacity must be 1-100")
        slot.max_active_campaigns = capacity
    if "is_active" in payload:
        slot.is_active = bool(payload["is_active"])
    db.commit()
    return {"id": slot.id, "code": slot.code, "name": slot.name, "daily_price_idr": slot.daily_price_idr, "max_active_campaigns": slot.max_active_campaigns, "is_active": slot.is_active}
