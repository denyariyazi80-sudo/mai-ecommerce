from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select, update
from sqlalchemy.orm import Session
from app.db import get_db
from app.dependencies import get_current_user
from app.models import Order, SellerOrder, Store, User
from app.case_models import OrderCase
from app.case_schemas import OrderCaseCreate, SellerCaseResponse, AdminCaseResolution

router = APIRouter(tags=["returns and disputes"])

def _admin(user: User):
    if user.role != "admin":
        raise HTTPException(status_code=403, detail="Administrator access is required")

def _data(case: OrderCase, order: Order):
    return {"id": case.id, "order_number": order.order_number, "buyer_user_id": case.buyer_user_id,
            "case_type": case.case_type, "reason": case.reason, "evidence_url": case.evidence_url,
            "status": case.status, "seller_response": case.seller_response,
            "admin_note": case.admin_note, "created_at": case.created_at, "updated_at": case.updated_at}

@router.post("/orders/{order_number}/cases", status_code=status.HTTP_201_CREATED)
def create_case(order_number: str, payload: OrderCaseCreate, user: User = Depends(get_current_user),
                db: Session = Depends(get_db)):
    order = db.scalar(select(Order).where(Order.order_number == order_number, Order.user_id == user.id))
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    if order.payment_status not in {"paid", "refunded"} or order.status not in {"shipped", "completed", "refunded"}:
        raise HTTPException(status_code=409, detail="Return or dispute cases are available after shipment")
    existing = db.scalar(select(OrderCase).where(OrderCase.order_id == order.id))
    if existing:
        raise HTTPException(status_code=409, detail="A case already exists for this order")
    case = OrderCase(order_id=order.id, buyer_user_id=user.id, case_type=payload.case_type,
                     reason=payload.reason, evidence_url=str(payload.evidence_url or ""))
    db.add(case)
    db.commit()
    db.refresh(case)
    return _data(case, order)

@router.get("/orders/{order_number}/cases")
def get_case(order_number: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    order = db.scalar(select(Order).where(Order.order_number == order_number, Order.user_id == user.id))
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    case = db.scalar(select(OrderCase).where(OrderCase.order_id == order.id))
    return _data(case, order) if case else None

@router.get("/seller/order-cases")
def seller_cases(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if user.role != "seller":
        raise HTTPException(status_code=403, detail="Seller access is required")
    store = db.scalar(select(Store).where(Store.owner_user_id == user.id))
    if store is None:
        return []
    rows = db.execute(select(OrderCase, Order).join(Order, Order.id == OrderCase.order_id)
        .join(SellerOrder, SellerOrder.order_id == Order.id)
        .where(SellerOrder.store_id == store.id).order_by(OrderCase.created_at.desc())).all()
    return [_data(case, order) for case, order in rows]

@router.post("/seller/order-cases/{case_id}/respond")
def seller_respond(case_id: int, payload: SellerCaseResponse, user: User = Depends(get_current_user),
                   db: Session = Depends(get_db)):
    if user.role != "seller":
        raise HTTPException(status_code=403, detail="Seller access is required")
    store = db.scalar(select(Store).where(Store.owner_user_id == user.id))
    case = db.get(OrderCase, case_id)
    if store is None or case is None or db.scalar(select(SellerOrder).where(
        SellerOrder.order_id == case.order_id, SellerOrder.store_id == store.id)) is None:
        raise HTTPException(status_code=404, detail="Case not found")
    if case.status not in {"open", "need_more_info"}:
        raise HTTPException(status_code=409, detail="Case is no longer accepting seller responses")
    case.seller_response = payload.response
    case.status = "seller_responded"
    case.updated_at = datetime.now(timezone.utc)
    db.commit()
    return _data(case, db.get(Order, case.order_id))

@router.get("/admin/order-cases")
def admin_cases(case_status: str = "open", admin: User = Depends(get_current_user),
                db: Session = Depends(get_db)):
    _admin(admin)
    allowed = {"open", "seller_responded", "need_more_info", "resolved", "rejected"}
    if case_status not in allowed:
        raise HTTPException(status_code=422, detail="Invalid case status")
    rows = db.execute(select(OrderCase, Order).join(Order, Order.id == OrderCase.order_id)
        .where(OrderCase.status == case_status).order_by(OrderCase.created_at.asc())).all()
    return [_data(case, order) for case, order in rows]

@router.post("/admin/order-cases/{case_id}/resolve")
def resolve_case(case_id: int, payload: AdminCaseResolution, admin: User = Depends(get_current_user),
                 db: Session = Depends(get_db)):
    _admin(admin)
    case = db.get(OrderCase, case_id)
    if case is None:
        raise HTTPException(status_code=404, detail="Case not found")
    if case.status not in {"open", "seller_responded", "need_more_info"}:
        raise HTTPException(status_code=409, detail="Case is already closed")
    case.status = payload.action
    case.admin_note = payload.note
    case.resolved_by_user_id = admin.id if payload.action in {"resolved", "rejected"} else None
    case.updated_at = datetime.now(timezone.utc)
    db.commit()
    return _data(case, db.get(Order, case.order_id))
