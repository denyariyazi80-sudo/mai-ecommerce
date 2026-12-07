from datetime import datetime, timezone
from uuid import uuid4
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.db import get_db
from app.dependencies import get_current_user
from app.models import User
from app.reward_models import BuyerPointLedgerEntry
from app.reward_campaign_models import BuyerMission, BuyerVoucher, BuyerVoucherRedemption

router = APIRouter(prefix="/rewards", tags=["buyer rewards"])


def _today_key() -> str:
    return datetime.now(ZoneInfo("Asia/Jakarta")).date().isoformat()

def _expired(value: datetime | None, now: datetime) -> bool:
    if value is None:
        return False
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value <= now

def _balance(db: Session, user_id: int) -> int:
    return int(db.scalar(select(func.coalesce(func.sum(BuyerPointLedgerEntry.points), 0)).where(BuyerPointLedgerEntry.user_id == user_id)) or 0)


def _admin(user: User = Depends(get_current_user)) -> User:
    if user.role != "admin":
        raise HTTPException(status_code=403, detail="Administrator access is required")
    return user


class MissionCreate(BaseModel):
    title: str = Field(min_length=3, max_length=120)
    description: str = Field(default="", max_length=500)
    mission_type: str = Field(pattern="^daily_checkin$")
    reward_points: int = Field(gt=0, le=10000)


class VoucherCreate(BaseModel):
    code: str = Field(min_length=3, max_length=40, pattern="^[A-Za-z0-9_-]+$")
    title: str = Field(min_length=3, max_length=120)
    description: str = Field(default="", max_length=500)
    points_cost: int = Field(gt=0, le=1000000)
    discount_type: str = Field(pattern="^(fixed|percent)$")
    discount_value: int = Field(gt=0)
    min_spend_idr: int = Field(default=0, ge=0)
    stock_quantity: int = Field(default=0, ge=0)
    expires_at: datetime | None = None


@router.get("/me")
def my_rewards(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    balance = _balance(db, user.id)
    entries = db.scalars(
        select(BuyerPointLedgerEntry).where(BuyerPointLedgerEntry.user_id == user.id)
        .order_by(BuyerPointLedgerEntry.created_at.desc(), BuyerPointLedgerEntry.id.desc()).limit(50)
    ).all()
    return {
        "balance_points": balance,
        "earning_rule": "1 point per Rp1.000 of eligible completed and paid order value",
        "entries": [{
            "id": item.id, "points": item.points, "entry_type": item.entry_type,
            "source_type": item.source_type, "source_id": item.source_id,
            "description": item.description, "created_at": item.created_at.isoformat(),
        } for item in entries],
    }


@router.get("/missions")
def list_missions(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    # Daily check-in is one platform-wide action, not one claim per mission row.
    # Older databases may contain duplicate active daily_checkin records; expose
    # only one deterministic mission until admins clean up the legacy records.
    mission = db.scalar(
        select(BuyerMission)
        .where(
            BuyerMission.is_active.is_(True),
            BuyerMission.mission_type == "daily_checkin",
        )
        .order_by(BuyerMission.id.asc())
        .limit(1)
    )
    if mission is None:
        return []

    today = _today_key()
    claimed = db.scalar(select(BuyerPointLedgerEntry.id).where(
        BuyerPointLedgerEntry.user_id == user.id,
        BuyerPointLedgerEntry.source_type == "mission_daily",
        BuyerPointLedgerEntry.entry_type == "earned",
        # Match both the new global key and legacy per-mission keys.
        BuyerPointLedgerEntry.source_id.in_([f"daily:{today}", f"{mission.id}:{today}"]),
    ))
    return [{
        "id": mission.id,
        "title": mission.title,
        "description": mission.description,
        "mission_type": mission.mission_type,
        "reward_points": mission.reward_points,
        "claimed_today": bool(claimed),
    }]


@router.post("/missions/{mission_id}/claim")
def claim_mission(mission_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    mission = db.get(BuyerMission, mission_id)
    if mission is None or not mission.is_active:
        raise HTTPException(status_code=404, detail="Mission is unavailable")
    if mission.mission_type != "daily_checkin":
        raise HTTPException(status_code=409, detail="This mission is not claimable through daily check-in")

    today = _today_key()
    # Enforce one daily check-in reward per user across ALL daily mission rows.
    # The LIKE condition also recognizes claims made by the previous
    # per-mission implementation (source_id="<mission_id>:<date>").
    existing = db.scalar(select(BuyerPointLedgerEntry.id).where(
        BuyerPointLedgerEntry.user_id == user.id,
        BuyerPointLedgerEntry.source_type == "mission_daily",
        BuyerPointLedgerEntry.entry_type == "earned",
        BuyerPointLedgerEntry.source_id.like(f"%:{today}"),
    ))
    if existing:
        raise HTTPException(status_code=409, detail="Misi harian sudah diklaim hari ini")

    source_id = f"daily:{today}"
    db.add(BuyerPointLedgerEntry(
        user_id=user.id,
        points=mission.reward_points,
        entry_type="earned",
        source_type="mission_daily",
        source_id=source_id,
        description=f"Misi harian: {mission.title}",
    ))
    try:
        db.commit()
    except Exception:
        db.rollback()
        # A concurrent duplicate request must never award the check-in twice.
        raise HTTPException(status_code=409, detail="Misi harian sudah diklaim hari ini")
    return {
        "mission_id": mission.id,
        "points_awarded": mission.reward_points,
        "balance_points": _balance(db, user.id),
    }

@router.get("/vouchers")
def list_vouchers(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    now = datetime.now(timezone.utc)
    rows = db.scalars(select(BuyerVoucher).where(
        BuyerVoucher.is_active.is_(True), BuyerVoucher.stock_quantity > 0,
    ).order_by(BuyerVoucher.points_cost.asc())).all()
    return [{
        "id": item.id, "code": item.code, "title": item.title,
        "description": item.description, "points_cost": item.points_cost,
        "discount_type": item.discount_type, "discount_value": item.discount_value,
        "min_spend_idr": item.min_spend_idr, "stock_quantity": item.stock_quantity,
        "expires_at": item.expires_at.isoformat() if item.expires_at else None,
        "expired": bool(item.expires_at and item.expires_at <= now),
    } for item in rows if not _expired(item.expires_at, now)]


@router.get("/redemptions")
def my_redemptions(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(BuyerVoucherRedemption).where(
        BuyerVoucherRedemption.user_id == user.id,
    ).order_by(BuyerVoucherRedemption.created_at.desc())).all()
    result = []
    for row in rows:
        voucher = db.get(BuyerVoucher, row.voucher_id)
        result.append({
            "id": row.id, "redemption_code": row.redemption_code,
            "voucher_code": voucher.code if voucher else "",
            "title": voucher.title if voucher else "Voucher",
            "discount_type": voucher.discount_type if voucher else "",
            "discount_value": voucher.discount_value if voucher else 0,
            "min_spend_idr": voucher.min_spend_idr if voucher else 0,
            "points_spent": row.points_spent, "status": row.status,
            "created_at": row.created_at.isoformat(),
        })
    return result


@router.post("/vouchers/{voucher_id}/redeem", status_code=201)
def redeem_voucher(voucher_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    voucher = db.get(BuyerVoucher, voucher_id)
    now = datetime.now(timezone.utc)
    if voucher is None:
        raise HTTPException(status_code=404, detail="Voucher is unavailable")
    existing = db.scalar(select(BuyerVoucherRedemption).where(
        BuyerVoucherRedemption.user_id == user.id, BuyerVoucherRedemption.voucher_id == voucher.id,
    ))
    if existing:
        raise HTTPException(status_code=409, detail="You have already redeemed this voucher")
    if not voucher.is_active or voucher.stock_quantity <= 0 or _expired(voucher.expires_at, now):
        raise HTTPException(status_code=404, detail="Voucher is unavailable")
    balance = _balance(db, user.id)
    if balance < voucher.points_cost:
        raise HTTPException(status_code=409, detail="Insufficient reward points")
    claimed = db.execute(update(BuyerVoucher).where(
        BuyerVoucher.id == voucher.id, BuyerVoucher.is_active.is_(True), BuyerVoucher.stock_quantity > 0,
    ).values(stock_quantity=BuyerVoucher.stock_quantity - 1).execution_options(synchronize_session=False))
    if claimed.rowcount != 1:
        db.rollback()
        raise HTTPException(status_code=409, detail="Voucher stock is no longer available")
    redemption_code = f"RV-{uuid4().hex[:12].upper()}"
    db.add(BuyerVoucherRedemption(
        user_id=user.id, voucher_id=voucher.id, redemption_code=redemption_code,
        points_spent=voucher.points_cost, status="issued",
    ))
    db.add(BuyerPointLedgerEntry(
        user_id=user.id, points=-voucher.points_cost, entry_type="redeemed",
        source_type="voucher_redemption", source_id=redemption_code,
        description=f"Penukaran voucher {voucher.code}",
    ))
    db.commit()
    return {
        "redemption_code": redemption_code, "voucher_code": voucher.code,
        "title": voucher.title, "discount_type": voucher.discount_type,
        "discount_value": voucher.discount_value, "min_spend_idr": voucher.min_spend_idr,
        "points_spent": voucher.points_cost, "balance_points": _balance(db, user.id),
        "status": "issued",
    }


@router.post("/admin/missions", status_code=201)
def create_mission(payload: MissionCreate, _admin_user: User = Depends(_admin), db: Session = Depends(get_db)):
    mission = BuyerMission(**payload.model_dump())
    db.add(mission)
    db.commit()
    db.refresh(mission)
    return {"id": mission.id, "title": mission.title, "mission_type": mission.mission_type, "reward_points": mission.reward_points}


@router.post("/admin/vouchers", status_code=201)
def create_voucher(payload: VoucherCreate, _admin_user: User = Depends(_admin), db: Session = Depends(get_db)):
    if payload.discount_type == "percent" and payload.discount_value > 100:
        raise HTTPException(status_code=422, detail="Percentage discount cannot exceed 100")
    if payload.discount_type == "fixed" and payload.discount_value > 100000000:
        raise HTTPException(status_code=422, detail="Fixed discount is too large")
    if db.scalar(select(BuyerVoucher).where(BuyerVoucher.code == payload.code.upper())):
        raise HTTPException(status_code=409, detail="Voucher code already exists")
    values = payload.model_dump()
    values["code"] = payload.code.upper()
    voucher = BuyerVoucher(**values)
    db.add(voucher)
    db.commit()
    db.refresh(voucher)
    return {"id": voucher.id, "code": voucher.code, "title": voucher.title, "stock_quantity": voucher.stock_quantity}
