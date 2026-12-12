from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db import get_db
from app.dependencies import get_current_user
from app.models import Order, Product, SellerApplication, SellerOrder, Store, User
from app.seller_legal_models import SellerLegalProfile
from app.schemas import SellerApplicationResponse

router = APIRouter(prefix="/admin", tags=["admin moderation"])


def require_admin(current_user: User = Depends(get_current_user)) -> User:
    if current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Administrator access is required")
    return current_user


@router.get("/seller-program-interests", response_model=list[SellerApplicationResponse])
def list_seller_program_interests(
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    return list(
        db.scalars(
            select(SellerApplication)
            .where(
                SellerApplication.status == "approved",
                (
                    SellerApplication.mall_opt_in.is_(True)
                    | SellerApplication.homepage_ads_opt_in.is_(True)
                    | SellerApplication.game_promotion_opt_in.is_(True)
                    | (SellerApplication.event_interests != "")
                ),
            )
            .order_by(SellerApplication.created_at.desc())
        ).all()
    )


@router.get("/seller-applications", response_model=list[SellerApplicationResponse])
def list_seller_applications(
    application_status: str = "pending",
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    if application_status not in {"pending", "approved", "rejected"}:
        raise HTTPException(status_code=422, detail="Invalid application status")
    applications = db.scalars(
        select(SellerApplication)
        .where(SellerApplication.status == application_status)
        .order_by(SellerApplication.created_at.asc())
    ).all()
    results = []
    for application in applications:
        legal_profile = db.scalar(
            select(SellerLegalProfile).where(SellerLegalProfile.user_id == application.user_id)
        )
        item = SellerApplicationResponse.model_validate(application).model_dump()
        item["legal_status"] = legal_profile.legal_status if legal_profile else "missing"
        item["nib_number"] = legal_profile.nib_number if legal_profile else None
        results.append(item)
    return results


@router.post("/seller-applications/{application_id}/approve", response_model=SellerApplicationResponse)
def approve_seller_application(
    application_id: int,
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    application = db.get(SellerApplication, application_id)
    if application is None:
        raise HTTPException(status_code=404, detail="Seller application not found")
    if application.status != "pending":
        raise HTTPException(status_code=409, detail="Only pending applications can be approved")

    user = db.get(User, application.user_id)
    if user is None or user.status != "active":
        raise HTTPException(status_code=409, detail="Applicant account is unavailable")

    legal_profile = db.scalar(
        select(SellerLegalProfile).where(SellerLegalProfile.user_id == application.user_id)
    )
    if legal_profile is None or legal_profile.legal_status != "verified":
        raise HTTPException(
            status_code=409,
            detail="A verified NIB/legal profile is required before seller approval",
        )

    application.status = "approved"
    user.role = "seller"
    db.commit()
    db.refresh(application)
    return application


@router.post("/seller-applications/{application_id}/reject", response_model=SellerApplicationResponse)
def reject_seller_application(
    application_id: int,
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    application = db.get(SellerApplication, application_id)
    if application is None:
        raise HTTPException(status_code=404, detail="Seller application not found")
    if application.status != "pending":
        raise HTTPException(status_code=409, detail="Only pending applications can be rejected")

    application.status = "rejected"
    db.commit()
    db.refresh(application)
    return application



@router.get("/users")
def admin_list_users(
    role: str | None = None,
    status_filter: str | None = None,
    q: str | None = None,
    limit: int = 100,
    offset: int = 0,
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Return a safe, paginated user directory for the admin console."""
    from sqlalchemy import or_

    if role and role not in {"buyer", "seller", "admin"}:
        raise HTTPException(status_code=422, detail="Invalid user role")
    if status_filter and status_filter not in {"active", "inactive", "suspended"}:
        raise HTTPException(status_code=422, detail="Invalid user status")
    if limit < 1 or limit > 100:
        raise HTTPException(status_code=422, detail="Limit must be between 1 and 100")
    if offset < 0:
        raise HTTPException(status_code=422, detail="Offset must be zero or greater")

    query = (
        select(User, Store.name, SellerApplication.status)
        .outerjoin(Store, Store.owner_user_id == User.id)
        .outerjoin(SellerApplication, SellerApplication.user_id == User.id)
        .order_by(User.created_at.desc(), User.id.desc())
        .limit(limit)
        .offset(offset)
    )
    if role:
        query = query.where(User.role == role)
    if status_filter:
        query = query.where(User.status == status_filter)
    if q and q.strip():
        term = f"%{q.strip()}%"
        query = query.where(or_(
            User.full_name.ilike(term),
            User.username.ilike(term),
            User.email.ilike(term),
            User.phone.ilike(term),
        ))

    rows = db.execute(query).all()
    return [
        {
            "id": user.id,
            "full_name": user.full_name,
            "username": user.username,
            "email": user.email,
            "phone": user.phone,
            "role": user.role,
            "status": user.status,
            "created_at": user.created_at.isoformat(),
            "store_name": store_name,
            "seller_application_status": application_status,
        }
        for user, store_name, application_status in rows
    ]


@router.get("/dashboard/summary")
def admin_dashboard_summary(
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    return {
        "users_total": db.scalar(select(func.count(User.id))) or 0,
        "buyers_total": db.scalar(select(func.count(User.id)).where(User.role == "buyer")) or 0,
        "sellers_total": db.scalar(select(func.count(User.id)).where(User.role == "seller")) or 0,
        "seller_applications_pending": db.scalar(select(func.count(SellerApplication.id)).where(SellerApplication.status == "pending")) or 0,
        "stores_active": db.scalar(select(func.count(Store.id)).where(Store.status == "active")) or 0,
        "products_total": db.scalar(select(func.count(Product.id))) or 0,
        "products_active": db.scalar(select(func.count(Product.id)).where(Product.status == "active")) or 0,
        "orders_total": db.scalar(select(func.count(Order.id))) or 0,
        "orders_pending": db.scalar(select(func.count(Order.id)).where(Order.status == "pending")) or 0,
        "orders_cancelled": db.scalar(select(func.count(Order.id)).where(Order.status == "cancelled")) or 0,
        "gross_order_value_idr": db.scalar(select(func.coalesce(func.sum(Order.total_amount_idr), 0)).where(Order.status != "cancelled")) or 0,
    }


@router.get("/orders")
def admin_list_orders(
    order_status: str | None = None,
    limit: int = 50,
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    if order_status and order_status not in {"pending", "processing", "shipped", "completed", "cancelled"}:
        raise HTTPException(status_code=422, detail="Invalid order status")
    if limit < 1 or limit > 100:
        raise HTTPException(status_code=422, detail="Limit must be between 1 and 100")
    query = select(Order).order_by(Order.created_at.desc()).limit(limit)
    if order_status:
        query = select(Order).where(Order.status == order_status).order_by(Order.created_at.desc()).limit(limit)
    orders = db.scalars(query).all()
    return [
        {
            "order_number": order.order_number,
            "user_id": order.user_id,
            "status": order.status,
            "payment_status": order.payment_status,
            "payment_method": order.payment_method,
            "total_amount_idr": order.total_amount_idr,
            "created_at": order.created_at.isoformat(),
            "seller_orders": [
                {"store_id": item.store_id, "status": item.status, "total_amount_idr": item.total_amount_idr}
                for item in db.scalars(select(SellerOrder).where(SellerOrder.order_id == order.id)).all()
            ],
        }
        for order in orders
    ]
