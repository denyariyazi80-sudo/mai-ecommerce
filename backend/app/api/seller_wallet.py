from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Header, HTTPException, status
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db import get_db
from app.dependencies import get_current_user
from app.models import User
from app.payout_bank_models import SellerPayoutBankAccount
from app.payout_bank_security import mask_account_number
from app.wallet_models import SellerPayoutRequest, SellerWalletAccount, SellerWalletLedgerEntry
from app.wallet_schemas import (
    PayoutRequestCreate,
    PayoutRequestResponse,
    PayoutRequestReview,
    SellerWalletResponse,
    WalletLedgerEntryResponse,
)

router = APIRouter(tags=["seller wallet and payout"])
WITHDRAWAL_MINIMUM_IDR = 25_000


def _require_seller(user: User) -> None:
    if user.role != "seller":
        raise HTTPException(status_code=403, detail="Approved seller access is required")


def _require_admin(user: User) -> None:
    if user.role != "admin":
        raise HTTPException(status_code=403, detail="Administrator access is required")


def _get_or_create_wallet(db: Session, seller_user_id: int) -> SellerWalletAccount:
    wallet = db.scalar(
        select(SellerWalletAccount).where(SellerWalletAccount.user_id == seller_user_id)
    )
    if wallet is None:
        wallet = SellerWalletAccount(user_id=seller_user_id)
        db.add(wallet)
        db.commit()
        db.refresh(wallet)
    return wallet


def _payout_response(request: SellerPayoutRequest, bank: SellerPayoutBankAccount) -> dict:
    return {
        "id": request.id,
        "amount_idr": request.amount_idr,
        "status": request.status,
        "bank_name": bank.bank_name,
        "masked_account_number": mask_account_number(bank.account_number_last4),
        "seller_note": request.seller_note,
        "admin_note": request.admin_note,
        "created_at": request.created_at,
        "reviewed_at": request.reviewed_at,
    }


@router.get("/seller/wallet", response_model=SellerWalletResponse)
def get_seller_wallet(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _require_seller(current_user)
    wallet = _get_or_create_wallet(db, current_user.id)
    return {
        "available_balance_idr": wallet.available_balance_idr,
        "pending_balance_idr": wallet.pending_balance_idr,
        "reserved_balance_idr": wallet.reserved_balance_idr,
        "recovery_due_balance_idr": wallet.recovery_due_balance_idr,
        "withdrawal_minimum_idr": WITHDRAWAL_MINIMUM_IDR,
        "payout_available": wallet.available_balance_idr >= WITHDRAWAL_MINIMUM_IDR,
    }


@router.get("/seller/wallet/ledger", response_model=list[WalletLedgerEntryResponse])
def get_seller_wallet_ledger(
    limit: int = 50,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _require_seller(current_user)
    if limit < 1 or limit > 100:
        raise HTTPException(status_code=422, detail="Limit must be between 1 and 100")
    wallet = _get_or_create_wallet(db, current_user.id)
    entries = db.scalars(
        select(SellerWalletLedgerEntry)
        .where(SellerWalletLedgerEntry.wallet_account_id == wallet.id)
        .order_by(SellerWalletLedgerEntry.created_at.desc(), SellerWalletLedgerEntry.id.desc())
        .limit(limit)
    ).all()
    return entries


@router.get("/seller/payout-requests", response_model=list[PayoutRequestResponse])
def get_seller_payout_requests(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _require_seller(current_user)
    requests = db.scalars(
        select(SellerPayoutRequest)
        .where(SellerPayoutRequest.seller_user_id == current_user.id)
        .order_by(SellerPayoutRequest.created_at.desc())
    ).all()
    result = []
    for request in requests:
        bank = db.get(SellerPayoutBankAccount, request.bank_account_id)
        if bank is not None:
            result.append(_payout_response(request, bank))
    return result


@router.post(
    "/seller/payout-requests",
    response_model=PayoutRequestResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_seller_payout_request(
    payload: PayoutRequestCreate,
    idempotency_key: str = Header(alias="Idempotency-Key", min_length=16, max_length=140),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _require_seller(current_user)

    existing_request = db.scalar(
        select(SellerPayoutRequest).where(
            SellerPayoutRequest.idempotency_key == idempotency_key
        )
    )
    if existing_request:
        if existing_request.seller_user_id != current_user.id or existing_request.amount_idr != payload.amount_idr:
            raise HTTPException(status_code=409, detail="Idempotency key was already used for another request")
        bank = db.get(SellerPayoutBankAccount, existing_request.bank_account_id)
        return _payout_response(existing_request, bank)

    bank = db.scalar(
        select(SellerPayoutBankAccount).where(
            SellerPayoutBankAccount.user_id == current_user.id
        )
    )
    if bank is None or bank.verification_status != "verified":
        raise HTTPException(status_code=409, detail="A verified payout bank account is required")

    wallet = _get_or_create_wallet(db, current_user.id)
    reserved = db.execute(
        update(SellerWalletAccount)
        .where(
            SellerWalletAccount.id == wallet.id,
            SellerWalletAccount.available_balance_idr >= payload.amount_idr,
            SellerWalletAccount.recovery_due_balance_idr == 0,
        )
        .values(
            available_balance_idr=SellerWalletAccount.available_balance_idr - payload.amount_idr,
            reserved_balance_idr=SellerWalletAccount.reserved_balance_idr + payload.amount_idr,
            updated_at=datetime.now(timezone.utc),
        )
    )
    if reserved.rowcount != 1:
        db.rollback()
        raise HTTPException(status_code=409, detail="Insufficient available balance or seller recovery is outstanding")

    payout = SellerPayoutRequest(
        seller_user_id=current_user.id,
        bank_account_id=bank.id,
        amount_idr=payload.amount_idr,
        status="pending_review",
        idempotency_key=idempotency_key,
        seller_note=payload.seller_note,
    )
    db.add(payout)
    db.flush()
    db.add(
        SellerWalletLedgerEntry(
            wallet_account_id=wallet.id,
            seller_user_id=current_user.id,
            entry_type="payout_hold",
            balance_bucket="available",
            amount_idr=-payload.amount_idr,
            source_type="payout_request",
            source_id=str(payout.id),
            idempotency_key=f"payout-hold-{payout.id}",
            description="Saldo tersedia dicadangkan untuk permintaan pencairan",
        )
    )
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        duplicate = db.scalar(
            select(SellerPayoutRequest).where(
                SellerPayoutRequest.idempotency_key == idempotency_key
            )
        )
        if duplicate and duplicate.seller_user_id == current_user.id and duplicate.amount_idr == payload.amount_idr:
            bank = db.get(SellerPayoutBankAccount, duplicate.bank_account_id)
            return _payout_response(duplicate, bank)
        raise HTTPException(status_code=409, detail="Payout request could not be created")
    db.refresh(payout)
    db.refresh(wallet)
    return _payout_response(payout, bank)


@router.get("/admin/payout-requests", response_model=list[PayoutRequestResponse])
def list_admin_payout_requests(
    request_status: str = "pending_review",
    admin: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _require_admin(admin)
    if request_status not in {"pending_review", "approved_pending_provider", "rejected"}:
        raise HTTPException(status_code=422, detail="Invalid payout request status")
    requests = db.scalars(
        select(SellerPayoutRequest)
        .where(SellerPayoutRequest.status == request_status)
        .order_by(SellerPayoutRequest.created_at.asc())
    ).all()
    result = []
    for request in requests:
        bank = db.get(SellerPayoutBankAccount, request.bank_account_id)
        if bank is not None:
            result.append(_payout_response(request, bank))
    return result


@router.post("/admin/payout-requests/{request_id}/approve", response_model=PayoutRequestResponse)
def approve_payout_request(
    request_id: int,
    payload: PayoutRequestReview,
    admin: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _require_admin(admin)
    payout = db.get(SellerPayoutRequest, request_id)
    if payout is None:
        raise HTTPException(status_code=404, detail="Payout request not found")
    if payout.status != "pending_review":
        raise HTTPException(status_code=409, detail="Only pending payout requests can be approved")
    bank = db.get(SellerPayoutBankAccount, payout.bank_account_id)
    if bank is None or bank.verification_status != "verified":
        raise HTTPException(status_code=409, detail="Verified payout bank account is required")
    payout.status = "approved_pending_provider"
    payout.admin_note = payload.note
    payout.reviewed_by_user_id = admin.id
    payout.reviewed_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(payout)
    return _payout_response(payout, bank)


@router.post("/admin/payout-requests/{request_id}/reject", response_model=PayoutRequestResponse)
def reject_payout_request(
    request_id: int,
    payload: PayoutRequestReview,
    admin: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _require_admin(admin)
    if not payload.note:
        raise HTTPException(status_code=422, detail="A rejection reason is required")
    payout = db.get(SellerPayoutRequest, request_id)
    if payout is None:
        raise HTTPException(status_code=404, detail="Payout request not found")
    if payout.status != "pending_review":
        raise HTTPException(status_code=409, detail="Only pending payout requests can be rejected")
    wallet = db.scalar(
        select(SellerWalletAccount).where(
            SellerWalletAccount.user_id == payout.seller_user_id
        )
    )
    if wallet is None:
        raise HTTPException(status_code=409, detail="Seller wallet not found")
    released = db.execute(
        update(SellerWalletAccount)
        .where(
            SellerWalletAccount.id == wallet.id,
            SellerWalletAccount.reserved_balance_idr >= payout.amount_idr,
        )
        .values(
            available_balance_idr=SellerWalletAccount.available_balance_idr + payout.amount_idr,
            reserved_balance_idr=SellerWalletAccount.reserved_balance_idr - payout.amount_idr,
            updated_at=datetime.now(timezone.utc),
        )
    )
    if released.rowcount != 1:
        db.rollback()
        raise HTTPException(status_code=409, detail="Reserved balance could not be released safely")
    db.add(
        SellerWalletLedgerEntry(
            wallet_account_id=wallet.id,
            seller_user_id=payout.seller_user_id,
            entry_type="payout_release",
            balance_bucket="available",
            amount_idr=payout.amount_idr,
            source_type="payout_request",
            source_id=str(payout.id),
            idempotency_key=f"payout-release-{payout.id}",
            description="Saldo pencairan dikembalikan setelah permintaan ditolak",
        )
    )
    payout.status = "rejected"
    payout.admin_note = payload.note
    payout.reviewed_by_user_id = admin.id
    payout.reviewed_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(payout)
    bank = db.get(SellerPayoutBankAccount, payout.bank_account_id)
    return _payout_response(payout, bank)
