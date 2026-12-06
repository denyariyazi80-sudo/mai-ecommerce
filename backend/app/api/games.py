from datetime import datetime
from secrets import choice
from zoneinfo import ZoneInfo
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select, func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from app.db import get_db
from app.dependencies import get_current_user
from app.models import User
from app.reward_models import BuyerPointLedgerEntry
from app.game_models import BuyerGamePlay

router = APIRouter(prefix="/games", tags=["RAMEIN games"])
JAKARTA = ZoneInfo("Asia/Jakarta")
PRIZES = {"scratch": [(0, "Coba lagi besok"), (5, "5 poin"), (10, "10 poin"), (20, "20 poin")],
          "spin": [(0, "Belum beruntung"), (10, "10 poin"), (15, "15 poin"), (30, "30 poin")]}

class QuizAnswer(BaseModel):
    answer: str = Field(min_length=1, max_length=80)

def _today() -> str:
    return datetime.now(JAKARTA).date().isoformat()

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
    return {"date": today, "games": [{"game_type": key, "played_today": key in used} for key in ("scratch", "spin", "quiz")]}

@router.post("/{game_type}/play")
def play_game(game_type: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if game_type not in PRIZES:
        raise HTTPException(status_code=404, detail="Game tidak ditemukan")
    prize = choice(PRIZES[game_type])
    return _play(db, user, game_type, prize[0], prize[1])

@router.post("/quiz/answer")
def answer_quiz(payload: QuizAnswer, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    # Quiz harian: jawaban benar ditentukan server; klien tidak dapat mengirim jumlah poin.
    correct = payload.answer.strip().casefold() == "bandung"
    return _play(db, user, "quiz", 15 if correct else 0, "Jawaban benar" if correct else "Belum tepat")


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
