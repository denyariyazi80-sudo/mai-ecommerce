"""D1-native manual bank-transfer submission and admin verification."""
from fastapi import APIRouter, Depends, HTTPException, Query

from app.d1 import D1Database, get_d1
from app.d1_dependencies import get_current_user_d1
from app.payment_schemas import BankTransferReview, BankTransferSubmissionCreate
from app.d1_accounting import record_verified_order_payment

router = APIRouter(tags=["D1 bank transfer review"])


def _response(row: dict, order_number: str) -> dict:
    return {
        "id": row["id"], "order_number": order_number,
        "amount_idr": row["amount_idr"], "payer_name": row["payer_name"],
        "transfer_reference": row["transfer_reference"], "status": row["status"],
        "review_note": row["review_note"], "created_at": row["created_at"],
        "reviewed_at": row["reviewed_at"],
    }


@router.get("/orders/{order_number}/payment-submission")
async def get_my_payment_submission(
    order_number: str,
    user: dict = Depends(get_current_user_d1),
    db: D1Database = Depends(get_d1),
):
    order = await db.first(
        "SELECT id, order_number FROM orders WHERE order_number=? AND user_id=?",
        (order_number, user["id"]),
    )
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    row = await db.first("SELECT * FROM bank_transfer_submissions WHERE order_id=?", (order["id"],))
    return _response(row, order_number) if row else None


@router.post("/orders/{order_number}/payment-submission", status_code=201)
async def submit_bank_transfer(
    order_number: str,
    payload: BankTransferSubmissionCreate,
    user: dict = Depends(get_current_user_d1),
    db: D1Database = Depends(get_d1),
):
    order = await db.first(
        "SELECT * FROM orders WHERE order_number=? AND user_id=?",
        (order_number, user["id"]),
    )
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    if order["payment_method"] != "bank_transfer":
        raise HTTPException(status_code=409, detail="Manual transfer is only for bank transfer orders")
    if order["status"] != "pending" or order["payment_status"] != "unpaid":
        raise HTTPException(status_code=409, detail="Order is not awaiting payment")
    if payload.amount_idr != order["total_amount_idr"]:
        raise HTTPException(status_code=422, detail="Transfer amount must exactly match order total")
    existing = await db.first("SELECT * FROM bank_transfer_submissions WHERE order_id=?", (order["id"],))
    if existing and existing["status"] != "rejected":
        raise HTTPException(status_code=409, detail="A transfer submission already exists")
    if existing:
        await db.run(
            """UPDATE bank_transfer_submissions
               SET amount_idr=?, payer_name=?, transfer_reference=?, status='pending_review',
                   reviewed_by_user_id=NULL, review_note='', reviewed_at=NULL,
                   created_at=strftime('%Y-%m-%dT%H:%M:%fZ','now')
               WHERE id=? AND status='rejected'""",
            (payload.amount_idr, payload.payer_name.strip(), payload.transfer_reference.strip(), existing["id"]),
        )
        row = await db.first("SELECT * FROM bank_transfer_submissions WHERE id=?", (existing["id"],))
    else:
        await db.run(
            """INSERT INTO bank_transfer_submissions
               (order_id, buyer_user_id, amount_idr, payer_name, transfer_reference)
               VALUES (?, ?, ?, ?, ?)""",
            (order["id"], user["id"], payload.amount_idr, payload.payer_name.strip(), payload.transfer_reference.strip()),
        )
        row = await db.first("SELECT * FROM bank_transfer_submissions WHERE order_id=?", (order["id"],))
    return _response(row, order_number)


@router.get("/admin/payment-submissions")
async def list_bank_transfer_submissions(
    submission_status: str = Query(default="pending_review"),
    user: dict = Depends(get_current_user_d1),
    db: D1Database = Depends(get_d1),
):
    if user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Administrator access is required")
    if submission_status not in {"pending_review", "verified", "rejected"}:
        raise HTTPException(status_code=422, detail="Invalid submission status")
    rows = await db.all(
        """SELECT b.*, o.order_number FROM bank_transfer_submissions b
           JOIN orders o ON o.id=b.order_id
           WHERE b.status=? ORDER BY b.created_at ASC LIMIT 100""",
        (submission_status,),
    )
    return [_response(row, row["order_number"]) | {"buyer_user_id": row["buyer_user_id"]} for row in rows]


@router.post("/admin/payment-submissions/{submission_id}/review")
async def review_bank_transfer_submission(
    submission_id: int,
    payload: BankTransferReview,
    user: dict = Depends(get_current_user_d1),
    db: D1Database = Depends(get_d1),
):
    if user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Administrator access is required")
    row = await db.first(
        """SELECT b.*, o.payment_method, o.payment_status, o.status AS order_status
           FROM bank_transfer_submissions b JOIN orders o ON o.id=b.order_id
           WHERE b.id=?""",
        (submission_id,),
    )
    if row is None:
        raise HTTPException(status_code=404, detail="Payment submission not found")
    if row["status"] != "pending_review":
        raise HTTPException(status_code=409, detail="Only pending submissions can be reviewed")
    if row["payment_method"] != "bank_transfer":
        raise HTTPException(status_code=409, detail="Associated order is not a bank transfer")
    next_status = "verified" if payload.action == "verify" else "rejected"
    statements = [
        (
            """UPDATE bank_transfer_submissions
               SET status=?, reviewed_by_user_id=?, review_note=?,
                   reviewed_at=strftime('%Y-%m-%dT%H:%M:%fZ','now')
               WHERE id=? AND status='pending_review'
                 AND (? <> 'verified' OR EXISTS (
                     SELECT 1 FROM orders
                     WHERE id=? AND payment_method='bank_transfer'
                       AND payment_status='unpaid' AND status='pending'
                 ))""",
            (next_status, user["id"], payload.note.strip(), submission_id,
             next_status, row["order_id"]),
        ),
    ]
    if payload.action == "verify":
        statements.append((
            """UPDATE orders SET payment_status='paid'
               WHERE id=? AND payment_method='bank_transfer'
                 AND payment_status='unpaid' AND status='pending'
                 AND EXISTS (SELECT 1 FROM bank_transfer_submissions
                             WHERE id=? AND status='verified')""",
            (row["order_id"], submission_id),
        ))
    results = await db.batch(statements)
    if not results or results[0].meta.get("changes", 0) != 1:
        raise HTTPException(status_code=409, detail="Payment submission has already been reviewed")
    if payload.action == "verify" and results[1].meta.get("changes", 0) == 1:
        paid_order = await db.first("SELECT * FROM orders WHERE id=?", (row["order_id"],))
        await record_verified_order_payment(db, paid_order)
        await db.run(
            "UPDATE affiliate_commissions SET status='pending_delivery' WHERE order_id=? AND status='pending_payment'",
            (row["order_id"],),
        )
    updated = await db.first("SELECT * FROM bank_transfer_submissions WHERE id=?", (submission_id,))
    order = await db.first("SELECT order_number, payment_status FROM orders WHERE id=?", (row["order_id"],))
    return _response(updated, order["order_number"]) | {"payment_status": order["payment_status"]}
