from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db import get_db
from app.dependencies import get_current_user
from app.models import User
from app.payout_bank_models import SellerPayoutBankAccount
from app.payout_bank_schemas import (
    PayoutBankReviewRequest,
    SellerPayoutBankAccountCreate,
    SellerPayoutBankAccountResponse,
)
from app.payout_bank_security import (
    BankAccountEncryptionError,
    encrypt_account_number,
    mask_account_number,
)

router = APIRouter(tags=["seller payout bank account"])


def _response(account: SellerPayoutBankAccount) -> dict:
    return {
        "id": account.id,
        "bank_code": account.bank_code,
        "bank_name": account.bank_name,
        "account_holder_name": account.account_holder_name,
        "masked_account_number": mask_account_number(account.account_number_last4),
        "verification_status": account.verification_status,
        "verification_note": account.verification_note,
        "created_at": account.created_at,
        "updated_at": account.updated_at,
        "reviewed_at": account.reviewed_at,
    }


def require_admin(current_user: User = Depends(get_current_user)) -> User:
    if current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Administrator access is required")
    return current_user


@router.post(
    "/seller/payout-bank-account",
    response_model=SellerPayoutBankAccountResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_payout_bank_account(
    payload: SellerPayoutBankAccountCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if current_user.role != "seller":
        raise HTTPException(status_code=403, detail="Approved seller access is required")

    existing = db.scalar(
        select(SellerPayoutBankAccount).where(
            SellerPayoutBankAccount.user_id == current_user.id
        )
    )
    if existing:
        raise HTTPException(
            status_code=409,
            detail="A payout bank account already exists; contact support for a verified account change",
        )

    try:
        encrypted_number = encrypt_account_number(payload.account_number)
    except BankAccountEncryptionError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    account = SellerPayoutBankAccount(
        user_id=current_user.id,
        bank_code=payload.bank_code.upper(),
        bank_name=payload.bank_name.strip(),
        account_holder_name=payload.account_holder_name.strip(),
        account_number_encrypted=encrypted_number,
        account_number_last4=payload.account_number[-4:],
        verification_status="pending_review",
    )
    db.add(account)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="A payout bank account already exists")
    db.refresh(account)
    return _response(account)


@router.get(
    "/seller/payout-bank-account",
    response_model=SellerPayoutBankAccountResponse,
)
def get_my_payout_bank_account(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if current_user.role != "seller":
        raise HTTPException(status_code=403, detail="Approved seller access is required")
    account = db.scalar(
        select(SellerPayoutBankAccount).where(
            SellerPayoutBankAccount.user_id == current_user.id
        )
    )
    if account is None:
        raise HTTPException(status_code=404, detail="Payout bank account not found")
    return _response(account)


@router.get(
    "/admin/payout-bank-accounts",
    response_model=list[SellerPayoutBankAccountResponse],
)
def list_payout_bank_accounts(
    verification_status: str = "pending_review",
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    if verification_status not in {"pending_review", "verified", "rejected"}:
        raise HTTPException(status_code=422, detail="Invalid verification status")
    accounts = db.scalars(
        select(SellerPayoutBankAccount)
        .where(SellerPayoutBankAccount.verification_status == verification_status)
        .order_by(SellerPayoutBankAccount.created_at.asc())
    ).all()
    return [_response(account) for account in accounts]


@router.post(
    "/admin/payout-bank-accounts/{account_id}/verify",
    response_model=SellerPayoutBankAccountResponse,
)
def verify_payout_bank_account(
    account_id: int,
    payload: PayoutBankReviewRequest,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    account = db.get(SellerPayoutBankAccount, account_id)
    if account is None:
        raise HTTPException(status_code=404, detail="Payout bank account not found")
    if account.verification_status != "pending_review":
        raise HTTPException(status_code=409, detail="Only pending bank accounts can be verified")
    account.verification_status = "verified"
    account.verification_note = payload.note
    account.reviewed_by_user_id = admin.id
    account.reviewed_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(account)
    return _response(account)


@router.post(
    "/admin/payout-bank-accounts/{account_id}/reject",
    response_model=SellerPayoutBankAccountResponse,
)
def reject_payout_bank_account(
    account_id: int,
    payload: PayoutBankReviewRequest,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    account = db.get(SellerPayoutBankAccount, account_id)
    if account is None:
        raise HTTPException(status_code=404, detail="Payout bank account not found")
    if account.verification_status != "pending_review":
        raise HTTPException(status_code=409, detail="Only pending bank accounts can be rejected")
    if not payload.note:
        raise HTTPException(status_code=422, detail="A rejection reason is required")
    account.verification_status = "rejected"
    account.verification_note = payload.note
    account.reviewed_by_user_id = admin.id
    account.reviewed_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(account)
    return _response(account)
