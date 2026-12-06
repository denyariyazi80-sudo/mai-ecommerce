from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.dependencies import get_current_user
from app.models import SellerApplication, User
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
    return list(
        db.scalars(
            select(SellerApplication)
            .where(SellerApplication.status == application_status)
            .order_by(SellerApplication.created_at.asc())
        ).all()
    )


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
