"""D1 seller wallet, encrypted payout bank details, and payout review."""
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Header, HTTPException, Query

from app.d1 import D1Database, get_d1
from app.d1_dependencies import get_current_user_d1
from app.payout_bank_schemas import SellerPayoutBankAccountCreate, PayoutBankReviewRequest
from app.payout_bank_security import BankAccountEncryptionError, encrypt_account_number, mask_account_number
from app.wallet_schemas import PayoutRequestCreate, PayoutRequestReview

router = APIRouter(tags=["D1 seller wallet and payout"])
WITHDRAWAL_MINIMUM_IDR = 25000


def _seller(user: dict):
    if user["role"] != "seller":
        raise HTTPException(status_code=403, detail="Approved seller access is required")


def _admin(user: dict):
    if user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Administrator access is required")


def _bank_response(row: dict) -> dict:
    return {
        "id": row["id"], "bank_code": row["bank_code"], "bank_name": row["bank_name"],
        "account_holder_name": row["account_holder_name"],
        "masked_account_number": mask_account_number(row["account_number_last4"]),
        "verification_status": row["verification_status"],
        "verification_note": row["verification_note"], "created_at": row["created_at"],
        "updated_at": row["updated_at"], "reviewed_at": row["reviewed_at"],
    }


async def _wallet(db: D1Database, user_id: int) -> dict:
    await db.run(
        "INSERT OR IGNORE INTO seller_wallet_accounts(user_id) VALUES (?)",
        (user_id,),
    )
    return await db.first("SELECT * FROM seller_wallet_accounts WHERE user_id=?", (user_id,))


@router.get("/seller/payout-bank-account")
async def get_payout_bank_account(user: dict = Depends(get_current_user_d1), db: D1Database = Depends(get_d1)):
    _seller(user)
    row = await db.first("SELECT * FROM seller_payout_bank_accounts WHERE user_id=?", (user["id"],))
    return _bank_response(row) if row else None


@router.put("/seller/payout-bank-account")
async def upsert_payout_bank_account(
    payload: SellerPayoutBankAccountCreate,
    user: dict = Depends(get_current_user_d1),
    db: D1Database = Depends(get_d1),
):
    _seller(user)
    try:
        encrypted = encrypt_account_number(payload.account_number)
    except BankAccountEncryptionError as exc:
        raise HTTPException(status_code=503, detail="Bank account encryption is not configured") from exc
    existing = await db.first("SELECT * FROM seller_payout_bank_accounts WHERE user_id=?", (user["id"],))
    if existing and existing["verification_status"] == "verified":
        raise HTTPException(status_code=409, detail="Verified payout account is locked; contact support")
    values = (
        payload.bank_code.strip().upper(), payload.bank_name.strip(),
        payload.account_holder_name.strip(), encrypted, payload.account_number[-4:], user["id"],
    )
    if existing:
        await db.run(
            """UPDATE seller_payout_bank_accounts
               SET bank_code=?, bank_name=?, account_holder_name=?, account_number_encrypted=?,
                   account_number_last4=?, verification_status='pending_review',
                   verification_note=NULL, reviewed_by_user_id=NULL, reviewed_at=NULL,
                   updated_at=strftime('%Y-%m-%dT%H:%M:%fZ','now')
               WHERE user_id=?""",
            values,
        )
    else:
        await db.run(
            """INSERT INTO seller_payout_bank_accounts
               (bank_code,bank_name,account_holder_name,account_number_encrypted,account_number_last4,user_id)
               VALUES (?,?,?,?,?,?)""",
            values,
        )
    row = await db.first("SELECT * FROM seller_payout_bank_accounts WHERE user_id=?", (user["id"],))
    return _bank_response(row)


@router.get("/admin/payout-bank-accounts")
async def list_payout_bank_accounts(
    verification_status: str = Query(default="pending_review"),
    user: dict = Depends(get_current_user_d1),
    db: D1Database = Depends(get_d1),
):
    _admin(user)
    if verification_status not in {"pending_review", "verified", "rejected"}:
        raise HTTPException(status_code=422, detail="Invalid verification status")
    rows = await db.all(
        "SELECT * FROM seller_payout_bank_accounts WHERE verification_status=? ORDER BY created_at ASC",
        (verification_status,),
    )
    return [_bank_response(row) for row in rows]


@router.post("/admin/payout-bank-accounts/{account_id}/verify")
async def verify_payout_bank_account(
    account_id: int,
    payload: PayoutBankReviewRequest,
    user: dict = Depends(get_current_user_d1),
    db: D1Database = Depends(get_d1),
):
    return await _review_bank(account_id, "verified", payload.note or "", user, db)


@router.post("/admin/payout-bank-accounts/{account_id}/reject")
async def reject_payout_bank_account(
    account_id: int,
    payload: PayoutBankReviewRequest,
    user: dict = Depends(get_current_user_d1),
    db: D1Database = Depends(get_d1),
):
    if not payload.note:
        raise HTTPException(status_code=422, detail="A rejection reason is required")
    return await _review_bank(account_id, "rejected", payload.note, user, db)


async def _review_bank(account_id: int, next_status: str, note: str, user: dict, db: D1Database):
    _admin(user)
    result = await db.run(
        """UPDATE seller_payout_bank_accounts
           SET verification_status=?, verification_note=?, reviewed_by_user_id=?,
               reviewed_at=strftime('%Y-%m-%dT%H:%M:%fZ','now'),
               updated_at=strftime('%Y-%m-%dT%H:%M:%fZ','now')
           WHERE id=? AND verification_status='pending_review'""",
        (next_status, note.strip()[:500], user["id"], account_id),
    )
    if result.meta.get("changes", 0) != 1:
        raise HTTPException(status_code=409, detail="Pending payout bank account not found")
    return _bank_response(await db.first("SELECT * FROM seller_payout_bank_accounts WHERE id=?", (account_id,)))


@router.get("/seller/wallet")
async def get_seller_wallet(user: dict = Depends(get_current_user_d1), db: D1Database = Depends(get_d1)):
    _seller(user)
    wallet = await _wallet(db, user["id"])
    return {
        "available_balance_idr": wallet["available_balance_idr"],
        "pending_balance_idr": wallet["pending_balance_idr"],
        "reserved_balance_idr": wallet["reserved_balance_idr"],
        "recovery_due_balance_idr": wallet["recovery_due_balance_idr"],
        "withdrawal_minimum_idr": WITHDRAWAL_MINIMUM_IDR,
        "payout_available": wallet["available_balance_idr"] >= WITHDRAWAL_MINIMUM_IDR and wallet["recovery_due_balance_idr"] == 0,
    }


@router.get("/seller/wallet/ledger")
async def get_seller_wallet_ledger(
    limit: int = Query(default=50, ge=1, le=100),
    user: dict = Depends(get_current_user_d1),
    db: D1Database = Depends(get_d1),
):
    _seller(user)
    wallet = await _wallet(db, user["id"])
    return await db.all(
        """SELECT id, entry_type, balance_bucket, amount_idr, source_type,
                  source_id, description, created_at
           FROM seller_wallet_ledger WHERE wallet_account_id=?
           ORDER BY created_at DESC, id DESC LIMIT ?""",
        (wallet["id"], limit),
    )


@router.get("/seller/payout-requests")
async def get_seller_payout_requests(user: dict = Depends(get_current_user_d1), db: D1Database = Depends(get_d1)):
    _seller(user)
    return await db.all(
        """SELECT r.id, r.amount_idr, r.status, b.bank_name, b.account_number_last4,
                  r.seller_note, r.admin_note, r.created_at, r.reviewed_at
           FROM seller_payout_requests r JOIN seller_payout_bank_accounts b ON b.id=r.bank_account_id
           WHERE r.seller_user_id=? ORDER BY r.created_at DESC""",
        (user["id"],),
    )


@router.post("/seller/payout-requests", status_code=201)
async def create_seller_payout_request(
    payload: PayoutRequestCreate,
    idempotency_key: str = Header(alias="Idempotency-Key", min_length=16, max_length=140),
    user: dict = Depends(get_current_user_d1),
    db: D1Database = Depends(get_d1),
):
    _seller(user)
    existing = await db.first("SELECT * FROM seller_payout_requests WHERE idempotency_key=?", (idempotency_key,))
    if existing:
        if existing["seller_user_id"] != user["id"] or existing["amount_idr"] != payload.amount_idr:
            raise HTTPException(status_code=409, detail="Idempotency key was used for another payout")
        return existing
    bank = await db.first(
        "SELECT * FROM seller_payout_bank_accounts WHERE user_id=? AND verification_status='verified'",
        (user["id"],),
    )
    if bank is None:
        raise HTTPException(status_code=409, detail="A verified payout bank account is required")
    wallet = await _wallet(db, user["id"])
    results = await db.batch([
        (
            """INSERT INTO seller_payout_requests
               (seller_user_id,bank_account_id,amount_idr,status,idempotency_key,seller_note)
               SELECT ?,?,?, 'pending_review',?,?
               FROM seller_wallet_accounts
               WHERE user_id=? AND available_balance_idr>=? AND recovery_due_balance_idr=0""",
            (user["id"], bank["id"], payload.amount_idr, idempotency_key,
             payload.seller_note, user["id"], payload.amount_idr),
        ),
        (
            """UPDATE seller_wallet_accounts
               SET available_balance_idr=available_balance_idr-?,
                   reserved_balance_idr=reserved_balance_idr+?,
                   updated_at=strftime('%Y-%m-%dT%H:%M:%fZ','now')
               WHERE user_id=? AND EXISTS (
                   SELECT 1 FROM seller_payout_requests
                   WHERE idempotency_key=? AND status='pending_review'
               )""",
            (payload.amount_idr, payload.amount_idr, user["id"], idempotency_key),
        ),
        (
            """INSERT INTO seller_wallet_ledger
               (wallet_account_id,seller_user_id,entry_type,balance_bucket,amount_idr,
                source_type,source_id,idempotency_key,description)
               SELECT ?,?,'payout_hold','reserved',-?, 'payout_request',CAST(id AS TEXT),?,
                      'Dana ditahan untuk permintaan pencairan'
               FROM seller_payout_requests WHERE idempotency_key=?""",
            (wallet["id"], user["id"], payload.amount_idr, f"payout-hold-{idempotency_key}", idempotency_key),
        ),
    ])
    if not results or results[0].meta.get("changes", 0) != 1:
        raise HTTPException(status_code=409, detail="Saldo tersedia tidak mencukupi atau terdapat kewajiban pemulihan")
    return await db.first("SELECT * FROM seller_payout_requests WHERE idempotency_key=?", (idempotency_key,))


@router.get("/admin/payout-requests")
async def list_payout_requests(
    payout_status: str = Query(default="pending_review"),
    user: dict = Depends(get_current_user_d1),
    db: D1Database = Depends(get_d1),
):
    _admin(user)
    if payout_status not in {"pending_review", "approved_pending_provider", "rejected"}:
        raise HTTPException(status_code=422, detail="Invalid payout status")
    return await db.all(
        """SELECT r.*, u.full_name AS seller_name, b.bank_name,
                  b.account_holder_name, b.account_number_last4
           FROM seller_payout_requests r
           JOIN users u ON u.id=r.seller_user_id
           JOIN seller_payout_bank_accounts b ON b.id=r.bank_account_id
           WHERE r.status=? ORDER BY r.created_at ASC""",
        (payout_status,),
    )


@router.post("/admin/payout-requests/{request_id}/review")
async def review_payout_request(
    request_id: int,
    payload: PayoutRequestReview,
    action: str,
    user: dict = Depends(get_current_user_d1),
    db: D1Database = Depends(get_d1),
):
    _admin(user)
    if action not in {"approve", "reject"}:
        raise HTTPException(status_code=422, detail="Action must be approve or reject")
    row = await db.first("SELECT * FROM seller_payout_requests WHERE id=?", (request_id,))
    if row is None:
        raise HTTPException(status_code=404, detail="Payout request not found")
    if row["status"] != "pending_review":
        raise HTTPException(status_code=409, detail="Payout request has already been reviewed")
    next_status = "approved_pending_provider" if action == "approve" else "rejected"
    statements = [
        (
            """UPDATE seller_payout_requests
               SET status=?, admin_note=?, reviewed_by_user_id=?,
                   reviewed_at=strftime('%Y-%m-%dT%H:%M:%fZ','now')
               WHERE id=? AND status='pending_review'""",
            (next_status, (payload.note or "").strip(), user["id"], request_id),
        ),
    ]
    if action == "reject":
        wallet = await _wallet(db, row["seller_user_id"])
        statements.extend([
            (
                """UPDATE seller_wallet_accounts
                   SET reserved_balance_idr=reserved_balance_idr-?,
                       available_balance_idr=available_balance_idr+?,
                       updated_at=strftime('%Y-%m-%dT%H:%M:%fZ','now')
                   WHERE id=? AND reserved_balance_idr>=?""",
                (row["amount_idr"], row["amount_idr"], wallet["id"], row["amount_idr"]),
            ),
            (
                """INSERT INTO seller_wallet_ledger
                   (wallet_account_id,seller_user_id,entry_type,balance_bucket,amount_idr,
                    source_type,source_id,idempotency_key,description)
                   VALUES (?,?,'payout_release','available',?,'payout_request',?,?,?)""",
                (wallet["id"], row["seller_user_id"], row["amount_idr"], str(request_id),
                 f"payout-release-{request_id}", "Dana dikembalikan setelah pencairan ditolak"),
            ),
        ])
    results = await db.batch(statements)
    if not results or results[0].meta.get("changes", 0) != 1:
        raise HTTPException(status_code=409, detail="Payout request status changed")
    return await db.first("SELECT * FROM seller_payout_requests WHERE id=?", (request_id,))
