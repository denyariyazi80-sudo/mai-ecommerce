from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db import get_db
from app.dependencies import get_current_user
from app.models import User
from app.seller_legal_models import SellerLegalProfile
from app.seller_legal_schemas import (
    SellerLegalProfileResponse,
    SellerLegalProfileUpsert,
    SellerLegalReviewRequest,
)

router = APIRouter(tags=["seller legal verification"])


@router.put(
    "/seller/legal-profile",
    response_model=SellerLegalProfileResponse,
    status_code=status.HTTP_200_OK,
)
def submit_seller_legal_profile(
    payload: SellerLegalProfileUpsert,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if current_user.role not in {"buyer", "seller"}:
        raise HTTPException(status_code=403, detail="Seller applicant access is required")

    profile = db.scalar(
        select(SellerLegalProfile).where(SellerLegalProfile.user_id == current_user.id)
    )
    if profile and profile.legal_status == "verified":
        raise HTTPException(
            status_code=409,
            detail="Verified legal profile is locked; contact support to change NIB data",
        )

    if profile is None:
        profile = SellerLegalProfile(user_id=current_user.id, **payload.model_dump())
        db.add(profile)
    else:
        for field, value in payload.model_dump().items():
            setattr(profile, field, value)
        profile.legal_status = "pending_review"
        profile.verification_note = None
        profile.reviewed_by_user_id = None
        profile.reviewed_at = None

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="NIB is already registered to another seller account",
        )
    db.refresh(profile)
    return profile


@router.get("/seller/legal-profile", response_model=SellerLegalProfileResponse)
def get_my_seller_legal_profile(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = db.scalar(
        select(SellerLegalProfile).where(SellerLegalProfile.user_id == current_user.id)
    )
    if profile is None:
        raise HTTPException(status_code=404, detail="Seller legal profile not found")
    return profile


def require_admin(current_user: User = Depends(get_current_user)) -> User:
    if current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Administrator access is required")
    return current_user


@router.get(
    "/admin/seller-legal-profiles",
    response_model=list[SellerLegalProfileResponse],
)
def list_seller_legal_profiles(
    legal_status: str = "pending_review",
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    if legal_status not in {"pending_review", "verified", "rejected"}:
        raise HTTPException(status_code=422, detail="Invalid legal status")
    return list(
        db.scalars(
            select(SellerLegalProfile)
            .where(SellerLegalProfile.legal_status == legal_status)
            .order_by(SellerLegalProfile.submitted_at.asc())
        ).all()
    )


@router.post(
    "/admin/seller-legal-profiles/{profile_id}/verify",
    response_model=SellerLegalProfileResponse,
)
def verify_seller_legal_profile(
    profile_id: int,
    payload: SellerLegalReviewRequest,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    profile = db.get(SellerLegalProfile, profile_id)
    if profile is None:
        raise HTTPException(status_code=404, detail="Seller legal profile not found")
    if profile.legal_status != "pending_review":
        raise HTTPException(status_code=409, detail="Only pending legal profiles can be verified")
    profile.legal_status = "verified"
    profile.verification_note = payload.note
    profile.reviewed_by_user_id = admin.id
    profile.reviewed_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(profile)
    return profile


@router.post(
    "/admin/seller-legal-profiles/{profile_id}/reject",
    response_model=SellerLegalProfileResponse,
)
def reject_seller_legal_profile(
    profile_id: int,
    payload: SellerLegalReviewRequest,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    profile = db.get(SellerLegalProfile, profile_id)
    if profile is None:
        raise HTTPException(status_code=404, detail="Seller legal profile not found")
    if profile.legal_status != "pending_review":
        raise HTTPException(status_code=409, detail="Only pending legal profiles can be rejected")
    if not payload.note:
        raise HTTPException(status_code=422, detail="A rejection reason is required")
    profile.legal_status = "rejected"
    profile.verification_note = payload.note
    profile.reviewed_by_user_id = admin.id
    profile.reviewed_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(profile)
    return profile
