from datetime import date, datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field, ConfigDict
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db import get_db
from app.dependencies import get_current_user
from app.models import B2BRFQ, B2BQuotation, Store, User

router = APIRouter(prefix="/b2b", tags=["B2B procurement"])


class RFQCreate(BaseModel):
    title: str = Field(min_length=3, max_length=180)
    description: str = Field(default="", max_length=3000)
    quantity: int = Field(gt=0, le=10_000_000)
    unit: str = Field(default="pcs", min_length=1, max_length=40)
    target_price_idr: int | None = Field(default=None, gt=0, le=1_000_000_000)
    delivery_city: str = Field(min_length=2, max_length=120)
    needed_by: date | None = None


class RFQResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    buyer_user_id: int
    title: str
    description: str
    quantity: int
    unit: str
    target_price_idr: int | None
    delivery_city: str
    needed_by: date | None
    status: str
    created_at: datetime


class QuotationCreate(BaseModel):
    unit_price_idr: int = Field(gt=0, le=1_000_000_000)
    minimum_order_quantity: int = Field(default=1, ge=1, le=10_000_000)
    lead_time_days: int = Field(default=7, ge=1, le=365)
    notes: str = Field(default="", max_length=1000)
    validity_days: int = Field(default=7, ge=1, le=90)


class QuotationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    rfq_id: int
    store_id: int
    seller_user_id: int
    unit_price_idr: int
    minimum_order_quantity: int
    lead_time_days: int
    notes: str
    validity_days: int
    status: str
    created_at: datetime


def _buyer(user: User):
    if user.role not in {"buyer", "admin"}:
        raise HTTPException(status_code=403, detail="Akun pembeli bisnis diperlukan")


def _seller_store(db: Session, user: User) -> Store:
    if user.role != "seller":
        raise HTTPException(status_code=403, detail="Akun seller terverifikasi diperlukan")
    store = db.scalar(select(Store).where(Store.owner_user_id == user.id, Store.status == "active"))
    if store is None:
        raise HTTPException(status_code=403, detail="Toko seller aktif tidak ditemukan")
    return store


@router.post("/rfqs", response_model=RFQResponse, status_code=status.HTTP_201_CREATED)
def create_rfq(payload: RFQCreate, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _buyer(current_user)
    if payload.needed_by and payload.needed_by < date.today():
        raise HTTPException(status_code=422, detail="Tanggal kebutuhan tidak boleh di masa lalu")
    rfq = B2BRFQ(
        buyer_user_id=current_user.id,
        title=payload.title.strip(),
        description=payload.description.strip(),
        quantity=payload.quantity,
        unit=payload.unit.strip(),
        target_price_idr=payload.target_price_idr,
        delivery_city=payload.delivery_city.strip(),
        needed_by=payload.needed_by,
        status="open",
    )
    db.add(rfq)
    db.commit()
    db.refresh(rfq)
    return rfq


@router.get("/rfqs/me", response_model=list[RFQResponse])
def my_rfqs(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _buyer(current_user)
    return db.scalars(select(B2BRFQ).where(B2BRFQ.buyer_user_id == current_user.id).order_by(B2BRFQ.created_at.desc())).all()


@router.get("/rfqs/open", response_model=list[RFQResponse])
def open_rfqs(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _seller_store(db, current_user)
    return db.scalars(select(B2BRFQ).where(B2BRFQ.status == "open").order_by(B2BRFQ.created_at.desc())).all()


@router.post("/rfqs/{rfq_id}/quotations", response_model=QuotationResponse, status_code=status.HTTP_201_CREATED)
def submit_quotation(rfq_id: int, payload: QuotationCreate, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    store = _seller_store(db, current_user)
    rfq = db.get(B2BRFQ, rfq_id)
    if rfq is None or rfq.status != "open":
        raise HTTPException(status_code=404, detail="Permintaan penawaran tidak tersedia")
    quote = B2BQuotation(
        rfq_id=rfq.id,
        store_id=store.id,
        seller_user_id=current_user.id,
        unit_price_idr=payload.unit_price_idr,
        minimum_order_quantity=payload.minimum_order_quantity,
        lead_time_days=payload.lead_time_days,
        notes=payload.notes.strip(),
        validity_days=payload.validity_days,
        status="sent",
    )
    db.add(quote)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Toko sudah mengirim penawaran untuk permintaan ini")
    db.refresh(quote)
    return quote


@router.get("/rfqs/{rfq_id}/quotations", response_model=list[QuotationResponse])
def list_quotations(rfq_id: int, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _buyer(current_user)
    rfq = db.get(B2BRFQ, rfq_id)
    if rfq is None or rfq.buyer_user_id != current_user.id:
        raise HTTPException(status_code=404, detail="Permintaan penawaran tidak ditemukan")
    return db.scalars(select(B2BQuotation).where(B2BQuotation.rfq_id == rfq_id).order_by(B2BQuotation.unit_price_idr.asc())).all()


@router.post("/rfqs/{rfq_id}/quotations/{quotation_id}/accept", response_model=QuotationResponse)
def accept_quotation(rfq_id: int, quotation_id: int, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _buyer(current_user)
    rfq = db.get(B2BRFQ, rfq_id)
    if rfq is None or rfq.buyer_user_id != current_user.id:
        raise HTTPException(status_code=404, detail="Permintaan penawaran tidak ditemukan")
    if rfq.status != "open":
        raise HTTPException(status_code=409, detail="Permintaan ini sudah ditutup")
    quote = db.scalar(select(B2BQuotation).where(B2BQuotation.id == quotation_id, B2BQuotation.rfq_id == rfq_id))
    if quote is None or quote.status != "sent":
        raise HTTPException(status_code=404, detail="Penawaran tidak ditemukan")
    quote.status = "accepted"
    rfq.status = "awarded"
    db.commit()
    db.refresh(quote)
    return quote
