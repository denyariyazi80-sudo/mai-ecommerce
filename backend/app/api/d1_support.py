"""D1-native customer support tickets and conversations."""
from datetime import datetime, timezone
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.d1 import D1Database, get_d1
from app.d1_dependencies import get_current_user_d1
from app.support_schemas import SupportMessageCreate, SupportStatusUpdate, SupportTicketCreate

router = APIRouter(prefix="/support", tags=["D1 customer support"])


async def _ticket_data(db: D1Database, ticket: dict, include_internal: bool) -> dict:
    sql = "SELECT id, sender_user_id, message, is_internal, created_at FROM support_messages WHERE ticket_id=?"
    if not include_internal:
        sql += " AND is_internal=0"
    sql += " ORDER BY created_at ASC"
    messages = await db.all(sql, (ticket["id"],))
    return {
        "id": ticket["id"], "ticket_number": ticket["ticket_number"],
        "user_id": ticket["user_id"], "category": ticket["category"],
        "subject": ticket["subject"], "status": ticket["status"],
        "priority": ticket["priority"], "created_at": ticket["created_at"],
        "updated_at": ticket["updated_at"], "messages": messages,
    }


@router.post("/tickets", status_code=status.HTTP_201_CREATED)
async def create_ticket(
    payload: SupportTicketCreate,
    user: dict = Depends(get_current_user_d1),
    db: D1Database = Depends(get_d1),
):
    number = f"RAMEIN-{uuid4().hex[:10].upper()}"
    await db.batch([
        (
            """INSERT INTO support_tickets(ticket_number,user_id,category,subject,status)
               VALUES (?,?,?,?,'open')""",
            (number, user["id"], payload.category, payload.subject.strip()),
        ),
        (
            """INSERT INTO support_messages(ticket_id,sender_user_id,message)
               SELECT id,?,? FROM support_tickets WHERE ticket_number=?""",
            (user["id"], payload.message.strip(), number),
        ),
    ])
    ticket = await db.first("SELECT * FROM support_tickets WHERE ticket_number=?", (number,))
    return await _ticket_data(db, ticket, False)


@router.get("/tickets")
async def list_tickets(
    ticket_status: str | None = Query(default=None, alias="status"),
    user: dict = Depends(get_current_user_d1),
    db: D1Database = Depends(get_d1),
):
    allowed = {"open", "in_progress", "waiting_user", "resolved", "closed"}
    if ticket_status and ticket_status not in allowed:
        raise HTTPException(status_code=422, detail="Invalid ticket status")
    sql = "SELECT * FROM support_tickets WHERE 1=1"
    params = []
    if user["role"] != "admin":
        sql += " AND user_id=?"
        params.append(user["id"])
    if ticket_status:
        sql += " AND status=?"
        params.append(ticket_status)
    sql += " ORDER BY updated_at DESC LIMIT 100"
    rows = await db.all(sql, tuple(params))
    return [await _ticket_data(db, row, user["role"] == "admin") for row in rows]


@router.get("/tickets/{ticket_number}")
async def get_ticket(
    ticket_number: str,
    user: dict = Depends(get_current_user_d1),
    db: D1Database = Depends(get_d1),
):
    ticket = await db.first("SELECT * FROM support_tickets WHERE ticket_number=?", (ticket_number,))
    if ticket is None or (user["role"] != "admin" and ticket["user_id"] != user["id"]):
        raise HTTPException(status_code=404, detail="Support ticket not found")
    return await _ticket_data(db, ticket, user["role"] == "admin")


@router.post("/tickets/{ticket_number}/messages", status_code=status.HTTP_201_CREATED)
async def add_message(
    ticket_number: str,
    payload: SupportMessageCreate,
    user: dict = Depends(get_current_user_d1),
    db: D1Database = Depends(get_d1),
):
    ticket = await db.first("SELECT * FROM support_tickets WHERE ticket_number=?", (ticket_number,))
    if ticket is None or (user["role"] != "admin" and ticket["user_id"] != user["id"]):
        raise HTTPException(status_code=404, detail="Support ticket not found")
    if ticket["status"] in {"resolved", "closed"}:
        raise HTTPException(status_code=409, detail="Ticket is closed; create a new ticket")
    next_status = "in_progress" if user["role"] == "admin" else "open"
    await db.batch([
        (
            "INSERT INTO support_messages(ticket_id,sender_user_id,message) VALUES (?,?,?)",
            (ticket["id"], user["id"], payload.message.strip()),
        ),
        (
            """UPDATE support_tickets SET status=?, updated_at=?
               WHERE id=? AND status NOT IN ('resolved','closed')""",
            (next_status, datetime.now(timezone.utc).isoformat(), ticket["id"]),
        ),
    ])
    updated = await db.first("SELECT * FROM support_tickets WHERE id=?", (ticket["id"],))
    return await _ticket_data(db, updated, user["role"] == "admin")


@router.patch("/tickets/{ticket_number}/status")
async def update_ticket_status(
    ticket_number: str,
    payload: SupportStatusUpdate,
    user: dict = Depends(get_current_user_d1),
    db: D1Database = Depends(get_d1),
):
    if user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Administrator access is required")
    ticket = await db.first("SELECT * FROM support_tickets WHERE ticket_number=?", (ticket_number,))
    if ticket is None:
        raise HTTPException(status_code=404, detail="Support ticket not found")
    priority = payload.priority or ticket["priority"]
    await db.run(
        "UPDATE support_tickets SET status=?, priority=?, updated_at=? WHERE id=?",
        (payload.status, priority, datetime.now(timezone.utc).isoformat(), ticket["id"]),
    )
    updated = await db.first("SELECT * FROM support_tickets WHERE id=?", (ticket["id"],))
    return await _ticket_data(db, updated, True)
