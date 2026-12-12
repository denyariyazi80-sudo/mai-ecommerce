from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db import get_db
from app.dependencies import get_current_user
from app.logistics_models import CourierProvider, Shipment, ShipmentEvent
from app.experience_models import DeliveryExperienceReview
from app.models import Order, SellerOrder, Store, User

router = APIRouter(prefix="/logistics", tags=["logistics"])


class ManualShipmentCreate(BaseModel):
    courier_code: str = Field(min_length=2, max_length=40, pattern=r"^[a-z0-9_-]+$")
    service_name: str = Field(default="", max_length=100)
    tracking_number: str = Field(min_length=3, max_length=100)
    shipping_cost_idr: int | None = Field(default=None, ge=0)


@router.get("/providers")
def list_courier_providers(db: Session = Depends(get_db)):
    providers = db.scalars(select(CourierProvider).where(CourierProvider.enabled.is_(True)).order_by(CourierProvider.display_name)).all()
    return [{"code": item.code, "display_name": item.display_name, "integration_type": item.integration_type} for item in providers]


@router.post("/providers/bootstrap-manual")
def bootstrap_manual_provider(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if user.role != "admin":
        raise HTTPException(status_code=403, detail="Administrator access is required")
    provider = db.scalar(select(CourierProvider).where(CourierProvider.code == "manual"))
    if provider is None:
        provider = CourierProvider(code="manual", display_name="Ekspedisi manual", integration_type="manual", enabled=True)
        db.add(provider)
        db.commit()
    return {"code": provider.code, "enabled": provider.enabled}


@router.post("/seller-orders/{seller_order_id}/manual-shipment")
def create_manual_shipment(
    seller_order_id: int,
    payload: ManualShipmentCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if user.role != "seller":
        raise HTTPException(status_code=403, detail="Approved seller access is required")
    seller_order = db.get(SellerOrder, seller_order_id)
    if seller_order is None:
        raise HTTPException(status_code=404, detail="Seller order not found")
    store = db.scalar(select(Store).where(Store.owner_user_id == user.id, Store.status == "active"))
    if store is None or store.id != seller_order.store_id:
        raise HTTPException(status_code=404, detail="Seller order not found")
    if seller_order.status not in {"pending", "processing"}:
        raise HTTPException(status_code=409, detail="Shipment can only be recorded before dispatch")
    existing = db.scalar(select(Shipment).where(Shipment.seller_order_id == seller_order.id))
    if existing:
        raise HTTPException(status_code=409, detail="Shipment already exists for this seller order")
    provider = db.scalar(select(CourierProvider).where(CourierProvider.code == payload.courier_code, CourierProvider.enabled.is_(True)))
    if provider is None:
        raise HTTPException(status_code=422, detail="Courier provider is not enabled")
    shipment = Shipment(
        seller_order_id=seller_order.id, courier_code=provider.code,
        service_name=payload.service_name.strip(), tracking_number=payload.tracking_number.strip(),
        shipping_cost_idr=payload.shipping_cost_idr, status="booked",
    )
    seller_order.courier_name = provider.display_name
    seller_order.tracking_number = payload.tracking_number.strip()
    db.add(shipment)
    db.commit()
    db.refresh(shipment)
    return {"shipment_id": shipment.id, "courier_code": shipment.courier_code, "courier_name": provider.display_name, "tracking_number": shipment.tracking_number, "status": shipment.status}


@router.get("/orders/{order_number}/tracking")
def buyer_tracking(order_number: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    order = db.scalar(select(Order).where(Order.order_number == order_number, Order.user_id == user.id))
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    seller_orders = db.scalars(select(SellerOrder).where(SellerOrder.order_id == order.id).order_by(SellerOrder.id)).all()
    results = []
    for seller_order in seller_orders:
        shipment = db.scalar(select(Shipment).where(Shipment.seller_order_id == seller_order.id))
        events = db.scalars(select(ShipmentEvent).where(ShipmentEvent.shipment_id == shipment.id).order_by(ShipmentEvent.occurred_at) if shipment else select(ShipmentEvent).where(ShipmentEvent.id == -1)).all()
        results.append({
            "seller_order_id": seller_order.id, "courier_name": seller_order.courier_name,
            "tracking_number": seller_order.tracking_number,
            "shipment_status": shipment.status if shipment else seller_order.status,
            "events": [{"status": event.status, "description": event.description, "occurred_at": event.occurred_at.isoformat()} for event in events],
        })
    return {"order_number": order.order_number, "shipments": results}



class CourierProviderUpdate(BaseModel):
    enabled: bool


@router.get("/admin/providers")
def admin_list_providers(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if user.role != "admin":
        raise HTTPException(status_code=403, detail="Administrator access is required")
    providers = db.scalars(select(CourierProvider).order_by(CourierProvider.display_name)).all()
    return [{
        "id": item.id, "code": item.code, "display_name": item.display_name,
        "integration_type": item.integration_type, "enabled": item.enabled,
        "production_enabled": item.production_enabled,
    } for item in providers]


@router.patch("/admin/providers/{provider_id}")
def admin_update_provider(
    provider_id: int,
    payload: CourierProviderUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if user.role != "admin":
        raise HTTPException(status_code=403, detail="Administrator access is required")
    provider = db.get(CourierProvider, provider_id)
    if provider is None:
        raise HTTPException(status_code=404, detail="Courier provider not found")
    provider.enabled = payload.enabled
    # Production API activation is intentionally separate and cannot be toggled here.
    db.commit()
    return {"id": provider.id, "code": provider.code, "enabled": provider.enabled, "production_enabled": provider.production_enabled}


@router.get("/admin/shipments")
def admin_list_shipments(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if user.role != "admin":
        raise HTTPException(status_code=403, detail="Administrator access is required")
    shipments = db.scalars(select(Shipment).order_by(Shipment.created_at.desc()).limit(500)).all()
    return [{
        "id": item.id, "seller_order_id": item.seller_order_id, "courier_code": item.courier_code,
        "service_name": item.service_name, "tracking_number": item.tracking_number,
        "status": item.status, "shipping_cost_idr": item.shipping_cost_idr,
        "created_at": item.created_at.isoformat(),
    } for item in shipments]


@router.get("/reviews/summary")
def public_courier_review_summary(db: Session = Depends(get_db)):
    """Public, aggregate-only courier reputation; hidden reviews are excluded."""
    rows = db.execute(
        select(
            DeliveryExperienceReview.courier_name,
            func.count(DeliveryExperienceReview.id).label("review_count"),
            func.avg(DeliveryExperienceReview.rating).label("average_rating"),
            func.avg(DeliveryExperienceReview.punctuality_rating).label("average_punctuality"),
            func.avg(DeliveryExperienceReview.handling_rating).label("average_handling"),
            func.avg(DeliveryExperienceReview.courier_attitude_rating).label("average_attitude"),
        )
        .where(DeliveryExperienceReview.moderation_status == "published")
        .group_by(DeliveryExperienceReview.courier_name)
        .order_by(func.avg(DeliveryExperienceReview.rating).desc(), func.count(DeliveryExperienceReview.id).desc())
    ).all()
    return {
        "couriers": [{
            "courier_name": row.courier_name,
            "review_count": int(row.review_count),
            "average_rating": round(float(row.average_rating), 2),
            "average_punctuality": round(float(row.average_punctuality), 2),
            "average_handling": round(float(row.average_handling), 2),
            "average_attitude": round(float(row.average_attitude), 2),
        } for row in rows]
    }
