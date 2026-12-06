from uuid import uuid4
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.dependencies import get_current_user
from app.models import User
from app.support_models import SupportTicket, SupportMessage
from app.support_schemas import SupportTicketCreate, SupportMessageCreate, SupportStatusUpdate

router = APIRouter(prefix="/support", tags=["customer support"])


def _admin(user: User):
    if user.role != "admin":
        raise HTTPException(status_code=403, detail="Administrator access is required")


def _ticket_data(ticket: SupportTicket, db: Session, include_internal: bool):
    query = select(SupportMessage).where(SupportMessage.ticket_id == ticket.id).order_by(SupportMessage.created_at.asc())
    if not include_internal:
        query = query.where(SupportMessage.is_internal.is_(False))
    messages = db.scalars(query).all()
    return {
        "id": ticket.id, "ticket_number": ticket.ticket_number, "user_id": ticket.user_id,
        "category": ticket.category, "subject": ticket.subject, "status": ticket.status,
        "priority": ticket.priority, "created_at": ticket.created_at, "updated_at": ticket.updated_at,
        "messages": [{"id": m.id, "sender_user_id": m.sender_user_id, "message": m.message,
                      "is_internal": m.is_internal, "created_at": m.created_at} for m in messages],
    }


@router.post("/tickets", status_code=status.HTTP_201_CREATED)
def create_ticket(payload: SupportTicketCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    ticket = SupportTicket(ticket_number=f"MAI-{uuid4().hex[:10].upper()}", user_id=user.id,
                           category=payload.category, subject=payload.subject.strip(), status="open")
    db.add(ticket)
    db.flush()
    db.add(SupportMessage(ticket_id=ticket.id, sender_user_id=user.id, message=payload.message.strip()))
    db.commit()
    db.refresh(ticket)
    return _ticket_data(ticket, db, include_internal=False)


@router.get("/tickets")
def list_tickets(user: User = Depends(get_current_user), db: Session = Depends(get_db),
                 ticket_status: str | None = Query(default=None, alias="status")):
    query = select(SupportTicket).order_by(SupportTicket.updated_at.desc())
    if user.role != "admin":
        query = query.where(SupportTicket.user_id == user.id)
    if ticket_status:
        if ticket_status not in {"open", "in_progress", "waiting_user", "resolved", "closed"}:
            raise HTTPException(status_code=422, detail="Invalid ticket status")
        query = query.where(SupportTicket.status == ticket_status)
    tickets = db.scalars(query.limit(100)).all()
    return [_ticket_data(t, db, include_internal=user.role == "admin") for t in tickets]


@router.get("/tickets/{ticket_number}")
def get_ticket(ticket_number: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    ticket = db.scalar(select(SupportTicket).where(SupportTicket.ticket_number == ticket_number))
    if ticket is None or (user.role != "admin" and ticket.user_id != user.id):
        raise HTTPException(status_code=404, detail="Support ticket not found")
    return _ticket_data(ticket, db, include_internal=user.role == "admin")


@router.post("/tickets/{ticket_number}/messages", status_code=status.HTTP_201_CREATED)
def add_message(ticket_number: str, payload: SupportMessageCreate, user: User = Depends(get_current_user),
                db: Session = Depends(get_db)):
    ticket = db.scalar(select(SupportTicket).where(SupportTicket.ticket_number == ticket_number))
    if ticket is None or (user.role != "admin" and ticket.user_id != user.id):
        raise HTTPException(status_code=404, detail="Support ticket not found")
    if ticket.status in {"resolved", "closed"}:
        raise HTTPException(status_code=409, detail="Ticket is closed; create a new ticket")
    db.add(SupportMessage(ticket_id=ticket.id, sender_user_id=user.id, message=payload.message.strip()))
    ticket.status = "in_progress" if user.role == "admin" else "open"
    ticket.updated_at = datetime.now(timezone.utc)
    db.commit()
    return _ticket_data(ticket, db, include_internal=user.role == "admin")


@router.patch("/tickets/{ticket_number}/status")
def update_ticket_status(ticket_number: str, payload: SupportStatusUpdate,
                          user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _admin(user)
    ticket = db.scalar(select(SupportTicket).where(SupportTicket.ticket_number == ticket_number))
    if ticket is None:
        raise HTTPException(status_code=404, detail="Support ticket not found")
    ticket.status = payload.status
    if payload.priority is not None:
        ticket.priority = payload.priority
    ticket.updated_at = datetime.now(timezone.utc)
    db.commit()
    return _ticket_data(ticket, db, include_internal=True)
