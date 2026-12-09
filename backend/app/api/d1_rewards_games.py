"""D1-native buyer points, daily missions, and game rewards."""
import json
from datetime import datetime, timezone
from secrets import randbelow
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, model_validator

from app.d1 import D1Database, get_d1
from app.d1_dependencies import get_current_user_d1

router = APIRouter(tags=["D1 buyer rewards and games"])
JAKARTA = ZoneInfo("Asia/Jakarta")
DEFAULT_PRIZES = {
    "scratch": [{"points": 0, "label": "Coba lagi besok", "weight": 55}, {"points": 5, "label": "5 poin", "weight": 25}, {"points": 10, "label": "10 poin", "weight": 15}, {"points": 20, "label": "20 poin", "weight": 5}],
    "spin": [{"points": 0, "label": "Belum beruntung", "weight": 50}, {"points": 10, "label": "10 poin", "weight": 30}, {"points": 15, "label": "15 poin", "weight": 15}, {"points": 30, "label": "30 poin", "weight": 5}],
}


def _today() -> str:
    return datetime.now(JAKARTA).date().isoformat()


def _parse_utc(value: str | None) -> datetime | None:
    if not value:
        return None
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def _choose(prizes: list[dict]) -> dict:
    total = sum(item["weight"] for item in prizes)
    pick = randbelow(total)
    for item in prizes:
        pick -= item["weight"]
        if pick < 0:
            return item
    return prizes[-1]


async def _balance(db: D1Database, user_id: int) -> int:
    row = await db.first(
        "SELECT COALESCE(SUM(points),0) AS balance FROM buyer_point_ledger WHERE user_id=?",
        (user_id,),
    )
    return int(row["balance"] or 0)


@router.get("/rewards/me")
async def my_rewards(user: dict = Depends(get_current_user_d1), db: D1Database = Depends(get_d1)):
    entries = await db.all(
        """SELECT id, points, entry_type, source_type, source_id, description, created_at
           FROM buyer_point_ledger WHERE user_id=? ORDER BY created_at DESC, id DESC LIMIT 50""",
        (user["id"],),
    )
    return {
        "balance_points": await _balance(db, user["id"]),
        "earning_rule": "1 point per Rp1.000 of eligible completed and paid order value",
        "entries": entries,
    }


@router.get("/rewards/missions")
async def list_missions(user: dict = Depends(get_current_user_d1), db: D1Database = Depends(get_d1)):
    today = _today()
    mission = await db.first(
        """SELECT * FROM buyer_missions WHERE is_active=1 AND mission_type='daily_checkin'
           ORDER BY id ASC LIMIT 1"""
    )
    if mission is None:
        return []
    claim = await db.first(
        """SELECT id FROM buyer_point_ledger
           WHERE user_id=? AND source_type='mission_daily' AND entry_type='earned'
             AND source_id LIKE ?""",
        (user["id"], f"%:{today}"),
    )
    return [{
        "id": mission["id"], "title": mission["title"],
        "description": mission["description"], "mission_type": mission["mission_type"],
        "reward_points": mission["reward_points"], "claimed_today": claim is not None,
    }]


@router.post("/rewards/missions/{mission_id}/claim")
async def claim_mission(
    mission_id: int,
    user: dict = Depends(get_current_user_d1),
    db: D1Database = Depends(get_d1),
):
    mission = await db.first(
        "SELECT * FROM buyer_missions WHERE id=? AND is_active=1",
        (mission_id,),
    )
    if mission is None or mission["mission_type"] != "daily_checkin":
        raise HTTPException(status_code=404, detail="Mission is unavailable")
    today = _today()
    try:
        await db.run(
            """INSERT INTO buyer_point_ledger
               (user_id, points, entry_type, source_type, source_id, description)
               VALUES (?, ?, 'earned', 'mission_daily', ?, ?)""",
            (user["id"], mission["reward_points"], f"daily:{today}", f"Misi harian: {mission['title']}"),
        )
    except Exception as exc:
        raise HTTPException(status_code=409, detail="Misi harian sudah diklaim hari ini") from exc
    return {"mission_id": mission_id, "points_awarded": mission["reward_points"], "balance_points": await _balance(db, user["id"])}


class QuizAnswer(BaseModel):
    answer: str = Field(min_length=1, max_length=80)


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
            raise ValueError("Challenge games require a question and answer")
        if self.game_type in ("scratch", "spin") and (not self.prizes or sum(p.weight for p in self.prizes) > 100000):
            raise ValueError("Prize weights are required and must total at most 100,000")
        if self.starts_at and self.ends_at and self.ends_at <= self.starts_at:
            raise ValueError("Campaign end must be after start")
        return self


async def _active_campaign(db: D1Database, game_type: str) -> dict | None:
    now = datetime.now(timezone.utc)
    rows = await db.all(
        "SELECT * FROM buyer_game_campaigns WHERE game_type=? AND is_active=1 ORDER BY id DESC",
        (game_type,),
    )
    for row in rows:
        start = _parse_utc(row["starts_at"])
        end = _parse_utc(row["ends_at"])
        if (start is None or start <= now) and (end is None or end > now):
            return row
    return None


async def _play(db: D1Database, user: dict, game_type: str, points: int, outcome: str):
    today = _today()
    try:
        results = await db.batch([
            (
                """INSERT INTO buyer_game_plays
                   (user_id, game_type, play_date, points_awarded, outcome)
                   VALUES (?, ?, ?, ?, ?)""",
                (user["id"], game_type, today, points, outcome),
            ),
            (
                """INSERT INTO buyer_point_ledger
                   (user_id, points, entry_type, source_type, source_id, description)
                   SELECT ?, ?, 'earned', 'game_reward', ?, ?
                   WHERE ? > 0""",
                (user["id"], points, f"{game_type}:{today}", f"Hadiah game {game_type}: {outcome}", points),
            ),
        ])
    except Exception as exc:
        raise HTTPException(status_code=409, detail="Kesempatan bermain hari ini sudah digunakan") from exc
    return {
        "game_type": game_type, "points_awarded": points, "outcome": outcome,
        "balance_points": await _balance(db, user["id"]),
    }


@router.get("/games/me")
async def game_status(user: dict = Depends(get_current_user_d1), db: D1Database = Depends(get_d1)):
    today = _today()
    plays = await db.all(
        "SELECT game_type FROM buyer_game_plays WHERE user_id=? AND play_date=?",
        (user["id"], today),
    )
    used = {item["game_type"] for item in plays}
    return {
        "date": today,
        "games": [{"game_type": key, "played_today": key in used}
                  for key in ("scratch", "spin", "quiz", "word", "memory")],
    }


@router.post("/games/{game_type}/play")
async def play_game(game_type: str, user: dict = Depends(get_current_user_d1), db: D1Database = Depends(get_d1)):
    if game_type not in {"scratch", "spin"}:
        raise HTTPException(status_code=404, detail="Game not found")
    campaign = await _active_campaign(db, game_type)
    prizes = json.loads(campaign["prizes_json"]) if campaign else DEFAULT_PRIZES[game_type]
    if not prizes or any(int(item.get("weight", 0)) <= 0 for item in prizes):
        raise HTTPException(status_code=503, detail="Game prize configuration is invalid")
    prize = _choose(prizes)
    return await _play(db, user, game_type, int(prize["points"]), str(prize["label"]))


async def _answer_challenge(game_type: str, payload: QuizAnswer, user: dict, db: D1Database):
    campaign = await _active_campaign(db, game_type)
    default_answer = "Bandung" if game_type == "quiz" else ""
    answer = campaign["answer"] if campaign else default_answer
    if not answer:
        raise HTTPException(status_code=404, detail="No active challenge is configured")
    correct = payload.answer.strip().casefold() == answer.strip().casefold()
    return await _play(db, user, game_type, 15 if correct else 0, "Jawaban benar" if correct else "Belum tepat")


@router.post("/games/quiz/answer")
async def answer_quiz(payload: QuizAnswer, user: dict = Depends(get_current_user_d1), db: D1Database = Depends(get_d1)):
    return await _answer_challenge("quiz", payload, user, db)


@router.post("/games/word/answer")
async def answer_word(payload: QuizAnswer, user: dict = Depends(get_current_user_d1), db: D1Database = Depends(get_d1)):
    return await _answer_challenge("word", payload, user, db)


@router.post("/games/memory/answer")
async def answer_memory(payload: QuizAnswer, user: dict = Depends(get_current_user_d1), db: D1Database = Depends(get_d1)):
    return await _answer_challenge("memory", payload, user, db)


@router.get("/games/leaderboard")
async def games_leaderboard(
    user: dict = Depends(get_current_user_d1),
    db: D1Database = Depends(get_d1),
):
    rows = await db.all(
        """SELECT u.id AS user_id,
                  COALESCE(NULLIF(u.full_name, ''), u.username, 'Pemain RAMEIN') AS display_name,
                  COALESCE(SUM(CASE WHEN l.entry_type='earned' AND l.points > 0 THEN l.points ELSE 0 END), 0) AS points
           FROM users u
           LEFT JOIN buyer_point_ledger l ON l.user_id=u.id
           GROUP BY u.id, u.full_name, u.username
           HAVING SUM(CASE WHEN l.entry_type='earned' AND l.points > 0 THEN l.points ELSE 0 END) > 0
           ORDER BY points DESC, u.id ASC
           LIMIT 20"""
    )
    return [
        {"rank": index + 1, "display_name": row["display_name"],
         "points": int(row["points"]), "is_me": int(row["user_id"]) == int(user["id"])}
        for index, row in enumerate(rows)
    ]


@router.get("/games/campaigns/active")
async def active_game_campaigns(db: D1Database = Depends(get_d1)):
    now = datetime.now(timezone.utc)
    rows = await db.all(
        """SELECT id, title, game_type, question, starts_at, ends_at
           FROM buyer_game_campaigns WHERE is_active=1 ORDER BY id DESC"""
    )
    active = []
    for row in rows:
        start = datetime.fromisoformat(row["starts_at"].replace("Z", "+00:00")) if row["starts_at"] else None
        end = datetime.fromisoformat(row["ends_at"].replace("Z", "+00:00")) if row["ends_at"] else None
        if (start is None or start <= now) and (end is None or end > now):
            active.append(row)
    return active


@router.get("/games/missions")
async def game_missions(
    user: dict = Depends(get_current_user_d1),
    db: D1Database = Depends(get_d1),
):
    today = datetime.now(JAKARTA).date()
    daily = await db.first(
        """SELECT id, title, description, reward_points FROM buyer_missions
           WHERE is_active=1 AND mission_type='daily_checkin' ORDER BY id ASC LIMIT 1"""
    )
    daily_claim = await db.first(
        """SELECT id FROM buyer_point_ledger WHERE user_id=?
           AND source_type='mission_daily' AND source_id=? AND entry_type='earned'""",
        (user["id"], f"daily:{today.isoformat()}"),
    )
    week_start = today.fromordinal(today.toordinal() - today.weekday())
    week_end = today.fromordinal(week_start.toordinal() + 7)
    weekly_row = await db.first(
        """SELECT COUNT(*) AS progress FROM buyer_game_plays
           WHERE user_id=? AND play_date>=? AND play_date<?""",
        (user["id"], week_start.isoformat(), week_end.isoformat()),
    )
    weekly_progress = min(5, int((weekly_row or {}).get("progress", 0)))
    week_key = f"{today.isocalendar().year}-W{today.isocalendar().week:02d}"
    weekly_claim = await db.first(
        """SELECT id FROM buyer_point_ledger WHERE user_id=?
           AND source_type='mission_weekly' AND source_id=? AND entry_type='earned'""",
        (user["id"], f"weekly:{week_key}"),
    )
    return {
        "daily": {
            "progress": 1 if daily_claim else 0, "target": 1,
            "description": daily["description"] if daily else "Check-in harian",
            "claimed": daily_claim is not None, "completed": daily is not None and daily_claim is None,
            "reward_points": int(daily["reward_points"]) if daily else 0,
        },
        "weekly": {
            "progress": weekly_progress, "target": 5,
            "description": "Mainkan 5 permainan dalam satu minggu.",
            "claimed": weekly_claim is not None, "completed": weekly_progress >= 5,
            "reward_points": 25,
        },
    }


@router.post("/games/missions/{period}/claim")
async def claim_game_mission(
    period: str,
    user: dict = Depends(get_current_user_d1),
    db: D1Database = Depends(get_d1),
):
    today = datetime.now(JAKARTA).date()
    if period == "daily":
        mission = await db.first(
            """SELECT id, title, reward_points FROM buyer_missions
               WHERE is_active=1 AND mission_type='daily_checkin' ORDER BY id ASC LIMIT 1"""
        )
        if mission is None:
            raise HTTPException(status_code=404, detail="Misi harian belum tersedia")
        source_type = "mission_daily"
        source_id = f"daily:{today.isoformat()}"
        points = int(mission["reward_points"])
        description = f"Misi harian: {mission['title']}"
    elif period == "weekly":
        week_start = today.fromordinal(today.toordinal() - today.weekday())
        week_end = today.fromordinal(week_start.toordinal() + 7)
        count = await db.first(
            """SELECT COUNT(*) AS progress FROM buyer_game_plays
               WHERE user_id=? AND play_date>=? AND play_date<?""",
            (user["id"], week_start.isoformat(), week_end.isoformat()),
        )
        if int((count or {}).get("progress", 0)) < 5:
            raise HTTPException(status_code=409, detail="Selesaikan 5 permainan minggu ini terlebih dahulu")
        iso = today.isocalendar()
        source_type = "mission_weekly"
        source_id = f"weekly:{iso.year}-W{iso.week:02d}"
        points = 25
        description = "Hadiah misi mingguan"
    else:
        raise HTTPException(status_code=404, detail="Periode misi tidak dikenal")
    try:
        await db.run(
            """INSERT INTO buyer_point_ledger
               (user_id, points, entry_type, source_type, source_id, description)
               VALUES (?, ?, 'earned', ?, ?, ?)""",
            (user["id"], points, source_type, source_id, description),
        )
    except Exception as exc:
        raise HTTPException(status_code=409, detail="Hadiah misi sudah diklaim") from exc
    return {"period": period, "points_awarded": points, "balance_points": await _balance(db, user["id"])}


@router.post("/admin/games/campaigns")
async def create_game_campaign(
    payload: CampaignCreate,
    user: dict = Depends(get_current_user_d1),
    db: D1Database = Depends(get_d1),
):
    if user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Administrator access is required")
    await db.run(
        """INSERT INTO buyer_game_campaigns
           (title, game_type, question, answer, prizes_json, is_active, starts_at, ends_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            payload.title.strip(), payload.game_type, payload.question.strip(),
            payload.answer.strip(), json.dumps([p.model_dump() for p in payload.prizes]),
            int(payload.is_active),
            payload.starts_at.isoformat() if payload.starts_at else None,
            payload.ends_at.isoformat() if payload.ends_at else None,
        ),
    )
    return await db.first("SELECT * FROM buyer_game_campaigns ORDER BY id DESC LIMIT 1")
