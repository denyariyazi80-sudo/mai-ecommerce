from uuid import uuid4
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select, update
from sqlalchemy.orm import Session
from app.db import get_db
from app.dependencies import get_current_user
from app.models import Product, Store, User
from app.affiliate_models import AffiliateProfile, AffiliateProductLink, AffiliateCommission
from app.affiliate_schemas import AffiliateApply, AffiliateLinkCreate, AffiliateReview

router = APIRouter(tags=["affiliate creator center"])

def _admin(user: User = Depends(get_current_user)) -> User:
    if user.role != "admin":
        raise HTTPException(status_code=403, detail="Administrator access is required")
    return user

def _profile_data(p: AffiliateProfile) -> dict:
    return {"id": p.id, "user_id": p.user_id, "display_name": p.display_name, "channel_url": p.channel_url, "status": p.status, "commission_rate_bps": p.commission_rate_bps, "created_at": p.created_at.isoformat()}

@router.post("/affiliates/apply", status_code=201)
def apply_affiliate(payload: AffiliateApply, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if user.role == "admin":
        raise HTTPException(status_code=403, detail="Administrator accounts cannot register as affiliates")
    profile = db.scalar(select(AffiliateProfile).where(AffiliateProfile.user_id == user.id))
    if profile:
        raise HTTPException(status_code=409, detail="Affiliate application already exists")
    profile = AffiliateProfile(user_id=user.id, display_name=payload.display_name.strip(), channel_url=str(payload.channel_url))
    db.add(profile)
    db.commit()
    db.refresh(profile)
    return _profile_data(profile)

@router.get("/affiliates/me")
def my_affiliate_profile(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    profile = db.scalar(select(AffiliateProfile).where(AffiliateProfile.user_id == user.id))
    if not profile:
        return None
    links = db.scalars(select(AffiliateProductLink).where(AffiliateProductLink.affiliate_user_id == user.id).order_by(AffiliateProductLink.created_at.desc())).all()
    commissions = db.scalars(select(AffiliateCommission).where(
        AffiliateCommission.affiliate_user_id == user.id
    ).order_by(AffiliateCommission.created_at.desc())).all()
    return _profile_data(profile) | {
        "links": [{"id": x.id, "product_id": x.product_id, "code": x.code, "click_count": x.click_count} for x in links],
        "commissions": [{
            "order_id": x.order_id,
            "product_id": x.product_id,
            "eligible_sales_idr": x.eligible_sales_idr,
            "commission_rate_bps": x.commission_rate_bps,
            "commission_amount_idr": x.commission_amount_idr,
            "status": x.status,
            "created_at": x.created_at.isoformat(),
        } for x in commissions],
    }

@router.post("/affiliates/links", status_code=201)
def create_product_link(payload: AffiliateLinkCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    profile = db.scalar(select(AffiliateProfile).where(AffiliateProfile.user_id == user.id, AffiliateProfile.status == "approved"))
    if not profile:
        raise HTTPException(status_code=403, detail="Affiliate account must be approved first")
    product = db.get(Product, payload.product_id)
    store = db.get(Store, product.store_id) if product else None
    if not product or product.status != "active" or not store or store.status != "active":
        raise HTTPException(status_code=404, detail="Active product not found")
    if store.owner_user_id == user.id:
        raise HTTPException(status_code=409, detail="Self-promotion of own store products is not eligible")
    link = db.scalar(select(AffiliateProductLink).where(AffiliateProductLink.affiliate_user_id == user.id, AffiliateProductLink.product_id == product.id))
    if link is None:
        link = AffiliateProductLink(affiliate_user_id=user.id, product_id=product.id, code=uuid4().hex[:12].upper())
        db.add(link)
        db.commit()
        db.refresh(link)
    return {"code": link.code, "product_id": product.id, "product_slug": product.slug, "product_name": product.name, "click_count": link.click_count, "share_path": f"/r/{link.code}"}

@router.get("/r/{code}")
def track_affiliate_click(code: str, db: Session = Depends(get_db)):
    link = db.scalar(select(AffiliateProductLink).where(AffiliateProductLink.code == code))
    if not link:
        raise HTTPException(status_code=404, detail="Affiliate link not found")
    profile = db.scalar(select(AffiliateProfile).where(AffiliateProfile.user_id == link.affiliate_user_id, AffiliateProfile.status == "approved"))
    product = db.get(Product, link.product_id)
    store = db.get(Store, product.store_id) if product else None
    if not profile or not product or product.status != "active" or not store or store.status != "active":
        raise HTTPException(status_code=404, detail="Affiliate product is unavailable")
    db.execute(update(AffiliateProductLink).where(AffiliateProductLink.id == link.id).values(click_count=AffiliateProductLink.click_count + 1))
    db.commit()
    return {"product_slug": product.slug, "product_id": product.id, "product_name": product.name, "affiliate_code": code}

@router.get("/admin/affiliate-applications")
def list_affiliate_applications(status: str = "pending_review", _admin_user: User = Depends(_admin), db: Session = Depends(get_db)):
    if status not in {"pending_review", "approved", "rejected"}:
        raise HTTPException(status_code=422, detail="Invalid affiliate status")
    rows = db.scalars(select(AffiliateProfile).where(AffiliateProfile.status == status).order_by(AffiliateProfile.created_at.asc())).all()
    return [_profile_data(x) for x in rows]

@router.post("/admin/affiliate-applications/{profile_id}/review")
def review_affiliate_application(profile_id: int, payload: AffiliateReview, admin: User = Depends(_admin), db: Session = Depends(get_db)):
    profile = db.get(AffiliateProfile, profile_id)
    if not profile:
        raise HTTPException(status_code=404, detail="Affiliate application not found")
    if profile.status != "pending_review":
        raise HTTPException(status_code=409, detail="Application has already been reviewed")
    profile.status = "approved" if payload.action == "approve" else "rejected"
    profile.commission_rate_bps = payload.commission_rate_bps if payload.action == "approve" else 0
    db.commit()
    db.refresh(profile)
    return _profile_data(profile)
