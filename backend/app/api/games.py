from datetime import datetime, timezone
import json
from secrets import randbelow
from zoneinfo import ZoneInfo
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import select, func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from app.db import get_db
from app.dependencies import get_current_user
from app.models import User
from app.reward_models import BuyerPointLedgerEntry
from app.game_models import BuyerGamePlay
from app.game_campaign_models import BuyerGameCampaign

router = APIRouter(prefix="/games", tags=["RAMEIN games"])
JAKARTA = ZoneInfo("Asia/Jakarta")
DEFAULT_PRIZES = {"scratch": [{"points":0,"label":"Coba lagi besok","weight":55},{"points":5,"label":"5 poin","weight":25},{"points":10,"label":"10 poin","weight":15},{"points":20,"label":"20 poin","weight":5}], "spin": [{"points":0,"label":"Belum beruntung","weight":50},{"points":10,"label":"10 poin","weight":30},{"points":15,"label":"15 poin","weight":15},{"points":30,"label":"30 poin","weight":5}]}

class Prize(BaseModel):
    points: int = Field(ge=0, le=1000)
    label: str = Field(min_length=1, max_length=80)
    weight: int = Field(gt=0, le=10000)

class CampaignCreate(BaseModel):
    title: str = Field(min_length=3, max_length=120)
    game_type: str = Field(pattern="^(scratch|spin|quiz|word|memory)$")
    question: str = Field(default="", max_length=500)
    answer: str = Field(default="", max_length=120)
    prizes: list[Prize] = Field(default_factory=list, max_length=12)
    is_active: bool = True
    starts_at: datetime | None = None
    ends_at: datetime | None = None

    @model_validator(mode="after")
    def validate_campaign(self):
        if self.game_type in ("quiz", "word", "memory") and (not self.question.strip() or not self.answer.strip()):
            raise ValueError("Game berbasis tantangan harus memiliki pertanyaan dan jawaban")
        if self.game_type in ("scratch", "spin") and (not self.prizes or sum(p.weight for p in self.prizes) > 100000):
            raise ValueError("Hadiah wajib diisi; total bobot maksimal 100.000")
        if self.starts_at and self.ends_at and self.ends_at <= self.starts_at:
            raise ValueError("Waktu akhir harus setelah waktu mulai")
        return self

class QuizAnswer(BaseModel):
    answer: str = Field(min_length=1, max_length=80)

def _today() -> str:
    return datetime.now(JAKARTA).date().isoformat()

def _active_campaign(db: Session, game_type: str):
    now = datetime.now(timezone.utc)
    rows = db.scalars(select(BuyerGameCampaign).where(BuyerGameCampaign.game_type == game_type, BuyerGameCampaign.is_active.is_(True)).order_by(BuyerGameCampaign.id.desc())).all()
    for row in rows:
        start = row.starts_at.replace(tzinfo=timezone.utc) if row.starts_at and row.starts_at.tzinfo is None else row.starts_at
        end = row.ends_at.replace(tzinfo=timezone.utc) if row.ends_at and row.ends_at.tzinfo is None else row.ends_at
        if (start is None or start <= now) and (end is None or end > now):
            return row
    return None

def _admin(user: User = Depends(get_current_user)):
    if user.role != "admin":
        raise HTTPException(status_code=403, detail="Administrator access is required")
    return user

def _choose(prizes):
    pick = randbelow(sum(item["weight"] for item in prizes))
    for item in prizes:
        pick -= item["weight"]
        if pick < 0:
            return item
    return prizes[-1]

def _play(db: Session, user: User, game_type: str, points: int, outcome: str):
    row = BuyerGamePlay(user_id=user.id, game_type=game_type, play_date=_today(), points_awarded=points, outcome=outcome)
    db.add(row)
    if points:
        db.add(BuyerPointLedgerEntry(user_id=user.id, points=points, entry_type="earned",
            source_type="game_reward", source_id=f"{game_type}:{_today()}",
            description=f"Hadiah game {game_type}: {outcome}"))
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Kesempatan bermain hari ini sudah digunakan")
    return {"game_type": game_type, "points_awarded": points, "outcome": outcome, "balance_points":
        sum((entry.points or 0) for entry in db.scalars(select(BuyerPointLedgerEntry).where(BuyerPointLedgerEntry.user_id == user.id)).all())}

@router.get("/me")
def game_status(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    today = _today()
    plays = db.scalars(select(BuyerGamePlay).where(BuyerGamePlay.user_id == user.id, BuyerGamePlay.play_date == today)).all()
    used = {item.game_type for item in plays}
    return {"date": today, "games": [{"game_type": key, "played_today": key in used} for key in ("scratch", "spin", "quiz", "word", "memory")]}

@router.post("/{game_type}/play")
def play_game(game_type: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if game_type not in ("scratch", "spin"):
        raise HTTPException(status_code=404, detail="Game tidak ditemukan")
    campaign = _active_campaign(db, game_type)
    prizes = json.loads(campaign.prizes_json) if campaign else DEFAULT_PRIZES[game_type]
    prize = _choose(prizes)
    return _play(db, user, game_type, prize["points"], prize["label"])

@router.post("/quiz/answer")
def answer_quiz(payload: QuizAnswer, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    campaign = _active_campaign(db, "quiz")
    answer = campaign.answer if campaign else "Bandung"
    correct = payload.answer.strip().casefold() == answer.strip().casefold()
    return _play(db, user, "quiz", 15 if correct else 0, "Jawaban benar" if correct else "Belum tepat")



@router.post("/word/answer")
def answer_word(payload: QuizAnswer, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    campaign = _active_campaign(db, "word")
    if not campaign:
        raise HTTPException(status_code=404, detail="Tantangan Tebak Kata belum tersedia")
    correct = payload.answer.strip().casefold() == campaign.answer.strip().casefold()
    return _play(db, user, "word", 20 if correct else 0, "Kata berhasil ditebak" if correct else "Belum tepat")


@router.post("/memory/answer")
def answer_memory(payload: QuizAnswer, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    campaign = _active_campaign(db, "memory")
    if not campaign:
        raise HTTPException(status_code=404, detail="Tantangan Cocokkan Kartu belum tersedia")
    correct = payload.answer.strip().casefold() == campaign.answer.strip().casefold()
    return _play(db, user, "memory", 10 if correct else 0, "Pasangan kartu cocok" if correct else "Pasangan belum cocok")


@router.get("/missions")
def game_missions(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    from datetime import timedelta
    today = datetime.now(JAKARTA).date()
    today_key = today.isoformat()
    week_start = (today - timedelta(days=6)).isoformat()
    plays = db.scalars(select(BuyerGamePlay).where(
        BuyerGamePlay.user_id == user.id,
        BuyerGamePlay.play_date >= week_start,
        BuyerGamePlay.play_date <= today_key,
    )).all()
    daily_types = {p.game_type for p in plays if p.play_date == today_key}
    weekly_count = len(plays)
    daily_claim = db.scalar(select(BuyerPointLedgerEntry.id).where(
        BuyerPointLedgerEntry.user_id == user.id, BuyerPointLedgerEntry.source_type == "game_mission",
        BuyerPointLedgerEntry.source_id == f"daily:{today_key}", BuyerPointLedgerEntry.entry_type == "earned"))
    weekly_claim = db.scalar(select(BuyerPointLedgerEntry.id).where(
        BuyerPointLedgerEntry.user_id == user.id, BuyerPointLedgerEntry.source_type == "game_mission",
        BuyerPointLedgerEntry.source_id == f"weekly:{week_start}", BuyerPointLedgerEntry.entry_type == "earned"))
    return {
        "daily": {"title": "Pemain Aktif", "description": "Mainkan 3 game berbeda hari ini",
                  "progress": min(len(daily_types), 3), "target": 3,
                  "completed": len(daily_types) >= 3, "reward_points": 5, "claimed": bool(daily_claim)},
        "weekly": {"title": "Juara Mingguan", "description": "Selesaikan 7 permainan dalam 7 hari",
                   "progress": min(weekly_count, 7), "target": 7,
                   "completed": weekly_count >= 7, "reward_points": 25, "claimed": bool(weekly_claim)},
    }


@router.post("/missions/{period}/claim")
def claim_mission(period: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    from datetime import timedelta
    today = datetime.now(JAKARTA).date()
    today_key = today.isoformat()
    week_start = (today - timedelta(days=6)).isoformat()
    if period not in ("daily", "weekly"):
        raise HTTPException(status_code=404, detail="Misi tidak ditemukan")
    if period == "daily":
        completed_types = set(db.scalars(select(BuyerGamePlay.game_type).where(
            BuyerGamePlay.user_id == user.id, BuyerGamePlay.play_date == today_key)).all())
        completed = len(completed_types) >= 3
        source_id, reward = f"daily:{today_key}", 5
    else:
        weekly_plays = db.scalars(select(BuyerGamePlay.id).where(
            BuyerGamePlay.user_id == user.id, BuyerGamePlay.play_date >= week_start,
            BuyerGamePlay.play_date <= today_key)).all()
        completed = len(weekly_plays) >= 7
        source_id, reward = f"weekly:{week_start}", 25
    if not completed:
        raise HTTPException(status_code=409, detail="Target misi belum tercapai")
    exists = db.scalar(select(BuyerPointLedgerEntry.id).where(
        BuyerPointLedgerEntry.user_id == user.id, BuyerPointLedgerEntry.source_type == "game_mission",
        BuyerPointLedgerEntry.source_id == source_id, BuyerPointLedgerEntry.entry_type == "earned"))
    if exists:
        raise HTTPException(status_code=409, detail="Hadiah misi sudah pernah diklaim")
    db.add(BuyerPointLedgerEntry(user_id=user.id, points=reward, entry_type="earned",
        source_type="game_mission", source_id=source_id, description=f"Hadiah misi {period} RAMEIN"))
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Hadiah misi sudah pernah diklaim")
    balance = db.scalar(select(func.coalesce(func.sum(BuyerPointLedgerEntry.points), 0)).where(
        BuyerPointLedgerEntry.user_id == user.id))
    return {"period": period, "points_awarded": reward, "balance_points": int(balance)}


@router.get("/campaigns/active")
def active_campaigns(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    result = []
    for game_type in ("scratch", "spin", "quiz", "word", "memory"):
        item = _active_campaign(db, game_type)
        if item:
            result.append({"id": item.id, "title": item.title, "game_type": item.game_type, "question": item.question})
    return result

@router.get("/leaderboard")
def leaderboard(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.execute(
        select(User.id, User.full_name, func.coalesce(func.sum(BuyerPointLedgerEntry.points), 0).label("points"))
        .join(BuyerPointLedgerEntry, BuyerPointLedgerEntry.user_id == User.id)
        .group_by(User.id, User.full_name)
        .order_by(func.sum(BuyerPointLedgerEntry.points).desc(), User.id.asc())
        .limit(20)
    ).all()
    return [{"rank": index, "user_id": row.id, "display_name": row.full_name.split()[0] + " •••",
             "points": int(row.points), "is_me": row.id == user.id}
            for index, row in enumerate(rows, start=1)]


@router.get("/admin/campaigns")
def list_campaigns(_admin_user: User = Depends(_admin), db: Session = Depends(get_db)):
    rows = db.scalars(select(BuyerGameCampaign).order_by(BuyerGameCampaign.id.desc()).limit(100)).all()
    return [{"id": row.id, "title": row.title, "game_type": row.game_type, "question": row.question,
             "prizes": json.loads(row.prizes_json), "is_active": row.is_active,
             "starts_at": row.starts_at.isoformat() if row.starts_at else None,
             "ends_at": row.ends_at.isoformat() if row.ends_at else None} for row in rows]

@router.post("/admin/campaigns", status_code=201)
def create_campaign(payload: CampaignCreate, _admin_user: User = Depends(_admin), db: Session = Depends(get_db)):
    row = BuyerGameCampaign(title=payload.title, game_type=payload.game_type, question=payload.question,
        answer=payload.answer, prizes_json=json.dumps([p.model_dump() for p in payload.prizes]),
        is_active=payload.is_active, starts_at=payload.starts_at, ends_at=payload.ends_at)
    db.add(row)
    db.commit()
    db.refresh(row)
    return {"id": row.id, "title": row.title, "game_type": row.game_type, "is_active": row.is_active}

@router.patch("/admin/campaigns/{campaign_id}/status")
def set_campaign_status(campaign_id: int, is_active: bool, _admin_user: User = Depends(_admin), db: Session = Depends(get_db)):
    row = db.get(BuyerGameCampaign, campaign_id)
    if not row:
        raise HTTPException(status_code=404, detail="Campaign not found")
    row.is_active = is_active
    db.commit()
    return {"id": row.id, "is_active": row.is_active}
