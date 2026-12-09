"""D1-native authentication routes.

Kept separate from the SQLAlchemy router until the complete marketplace API
has been migrated. Mount this router only in the Cloudflare D1 application.
"""
from __future__ import annotations

import hashlib
import re
import secrets
from datetime import date, datetime, timedelta, timezone
from uuid import uuid4

import httpx
from pydantic import BaseModel, EmailStr, Field

import jwt
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.config import settings
from app.d1 import D1Database, get_d1
from app.schemas import LoginRequest, RegisterRequest, TokenResponse, UserResponse
from app.security import create_access_token, decode_access_token, hash_password, verify_password

router = APIRouter(prefix="/auth", tags=["authentication"])
_bearer = HTTPBearer(auto_error=False)

_USER_COLUMNS = """
    id, email, username, full_name, role, status, phone, birth_date, gender
"""


def _user_response(row: dict) -> UserResponse:
    if row.get("birth_date") and isinstance(row["birth_date"], str):
        row = {**row, "birth_date": date.fromisoformat(row["birth_date"])}
    return UserResponse.model_validate(row)


async def _active_referrer(db: D1Database, code: str | None) -> dict | None:
    if not code:
        return None
    row = await db.first(
        "SELECT user_id, code FROM referral_codes WHERE code = ? AND is_active = 1",
        (code.strip().upper(),),
    )
    if row is None:
        raise HTTPException(status_code=422, detail="Referral code is invalid or inactive")
    return row


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
async def register(payload: RegisterRequest, db: D1Database = Depends(get_d1)):
    email = str(payload.email).strip().lower()
    requested_username = payload.username.strip().lower() if payload.username else None

    if await db.first("SELECT id FROM users WHERE email = ?", (email,)):
        raise HTTPException(status_code=409, detail="Email sudah terdaftar")

    if requested_username:
        username = requested_username
        if await db.first("SELECT id FROM users WHERE username = ?", (username,)):
            raise HTTPException(status_code=409, detail="Username sudah digunakan")
    else:
        base = re.sub(r"[^a-z0-9_]", "", email.split("@", 1)[0])[:24]
        if len(base) < 4:
            base = f"user{uuid4().hex[:8]}"
        username = base
        for suffix in range(1, 1000):
            if not await db.first("SELECT id FROM users WHERE username = ?", (username,)):
                break
            username = f"{base[:27]}{suffix}"
        else:
            raise HTTPException(status_code=503, detail="Tidak dapat membuat username unik")

    referrer = await _active_referrer(db, payload.referral_code)
    own_code = f"MAI{uuid4().hex[:10].upper()}"
    while await db.first("SELECT id FROM referral_codes WHERE code = ?", (own_code,)):
        own_code = f"MAI{uuid4().hex[:10].upper()}"

    birth_date = payload.birth_date.isoformat() if payload.birth_date else None
    statements: list[tuple[str, tuple]] = [
        (
            """INSERT INTO users
               (email, username, full_name, phone, birth_date, gender, password_hash, role, status)
               VALUES (?, ?, ?, ?, ?, ?, ?, 'buyer', 'active')""",
            (
                email, username, payload.full_name.strip(), payload.phone.strip(),
                birth_date, payload.gender, hash_password(payload.password),
            ),
        ),
        (
            """INSERT INTO referral_codes (user_id, code)
               SELECT id, ? FROM users WHERE email = ?""",
            (own_code, email),
        ),
    ]

    if payload.account_type == "seller":
        statements.extend([
            (
                """INSERT INTO seller_applications
                   (user_id, business_name, contact_phone, description, store_name,
                    product_categories, mall_opt_in, homepage_ads_opt_in,
                    game_promotion_opt_in, event_interests, status)
                   SELECT id, ?, ?, '', ?, ?, ?, ?, ?, ?, 'pending'
                   FROM users WHERE email = ?""",
                (
                    payload.business_name.strip(), payload.phone.strip(),
                    payload.store_name.strip(), ", ".join(payload.product_categories),
                    int(payload.mall_opt_in), int(payload.homepage_ads_opt_in),
                    int(payload.game_promotion_opt_in), ", ".join(payload.event_interests), email,
                ),
            ),
            (
                """INSERT INTO seller_legal_profiles
                   (user_id, nib_number, business_entity_type, kbli_code, business_address)
                   SELECT id, ?, ?, ?, ? FROM users WHERE email = ?""",
                (
                    payload.nib_number, payload.business_entity_type,
                    payload.kbli_code, payload.business_address.strip(), email,
                ),
            ),
        ])

    if referrer:
        statements.append((
            """INSERT INTO referral_attributions
               (referrer_user_id, referred_user_id, referral_code)
               SELECT ?, id, ? FROM users WHERE email = ?""",
            (referrer["user_id"], referrer["code"], email),
        ))

    try:
        results = await db.batch(statements)
        if len(results) != len(statements) or any(not item.success for item in results):
            raise RuntimeError("D1 batch did not complete successfully")
    except Exception as exc:
        # Unique constraints also protect concurrent registrations.
        if await db.first("SELECT id FROM users WHERE email = ?", (email,)):
            raise HTTPException(status_code=409, detail="Email sudah terdaftar") from exc
        if await db.first("SELECT id FROM users WHERE username = ?", (username,)):
            raise HTTPException(status_code=409, detail="Username sudah digunakan") from exc
        raise HTTPException(status_code=503, detail="Pendaftaran belum dapat diproses, silakan coba kembali") from exc

    user = await db.first(f"SELECT {_USER_COLUMNS} FROM users WHERE email = ?", (email,))
    if user is None:
        raise HTTPException(status_code=500, detail="Akun berhasil dibuat tetapi profil tidak dapat dibaca")
    return TokenResponse(
        access_token=create_access_token(str(user["id"])),
        user=_user_response(user),
    )


@router.post("/login", response_model=TokenResponse)
async def login(payload: LoginRequest, db: D1Database = Depends(get_d1)):
    identifier = (payload.username or str(payload.email or "")).strip().lower()
    user = await db.first(
        f"SELECT {_USER_COLUMNS}, password_hash FROM users WHERE username = ? OR email = ? LIMIT 1",
        (identifier, identifier),
    )
    if not user or not verify_password(payload.password, user["password_hash"]):
        raise HTTPException(status_code=401, detail="Username atau password salah")
    if user["status"] != "active":
        raise HTTPException(status_code=403, detail="Account is not active")
    return TokenResponse(
        access_token=create_access_token(str(user["id"])),
        user=_user_response(user),
    )


@router.get("/me", response_model=UserResponse)
async def get_my_profile(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    db: D1Database = Depends(get_d1),
):
    if credentials is None:
        raise HTTPException(status_code=401, detail="Not authenticated")
    try:
        user_id = decode_access_token(credentials.credentials)
    except (jwt.InvalidTokenError, ValueError, TypeError) as exc:
        raise HTTPException(status_code=401, detail="Invalid or expired token") from exc
    user = await db.first(
        f"SELECT {_USER_COLUMNS} FROM users WHERE id = ?",
        (int(user_id),),
    )
    if user is None:
        raise HTTPException(status_code=401, detail="User not found")
    if user["status"] != "active":
        raise HTTPException(status_code=403, detail="Account is not active")
    return _user_response(user)


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ForgotPasswordResponse(BaseModel):
    message: str
    development_token: str | None = None


class ResetPasswordRequest(BaseModel):
    token: str = Field(min_length=32, max_length=256)
    new_password: str = Field(min_length=10, max_length=128)


_RESET_MESSAGE = "Jika email terdaftar, instruksi pemulihan kata sandi akan dikirim."


@router.post("/forgot-password", response_model=ForgotPasswordResponse)
async def forgot_password(payload: ForgotPasswordRequest, db: D1Database = Depends(get_d1)):
    email = str(payload.email).strip().lower()
    user = await db.first("SELECT id FROM users WHERE email = ?", (email,))
    if user is None:
        return ForgotPasswordResponse(message=_RESET_MESSAGE)

    now = datetime.now(timezone.utc)
    raw_token = secrets.token_urlsafe(32)
    digest = hashlib.sha256(raw_token.encode()).hexdigest()
    expires = (now + timedelta(minutes=30)).isoformat()
    await db.batch([
        (
            "UPDATE password_reset_tokens SET used_at = ? WHERE user_id = ? AND used_at IS NULL",
            (now.isoformat(), user["id"]),
        ),
        (
            "INSERT INTO password_reset_tokens (user_id, token_hash, expires_at) VALUES (?, ?, ?)",
            (user["id"], digest, expires),
        ),
    ])

    if settings.app_env.lower() == "development":
        return ForgotPasswordResponse(message=_RESET_MESSAGE, development_token=raw_token)

    if not settings.email_api_key or not settings.email_from:
        await db.run(
            "UPDATE password_reset_tokens SET used_at = ? WHERE token_hash = ? AND used_at IS NULL",
            (datetime.now(timezone.utc).isoformat(), digest),
        )
        return ForgotPasswordResponse(message=_RESET_MESSAGE)

    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.post(
                "https://api.resend.com/emails",
                headers={"Authorization": f"Bearer {settings.email_api_key}"},
                json={
                    "from": settings.email_from,
                    "to": [email],
                    "subject": "Pemulihan Kata Sandi RAMEIN",
                    "text": f"Token pemulihan RAMEIN: {raw_token}\\nBerlaku 30 menit dan hanya dapat digunakan satu kali.",
                },
            )
            response.raise_for_status()
    except Exception:
        await db.run(
            "UPDATE password_reset_tokens SET used_at = ? WHERE token_hash = ? AND used_at IS NULL",
            (datetime.now(timezone.utc).isoformat(), digest),
        )
    return ForgotPasswordResponse(message=_RESET_MESSAGE)


@router.post("/reset-password")
async def reset_password(payload: ResetPasswordRequest, db: D1Database = Depends(get_d1)):
    now = datetime.now(timezone.utc).isoformat()
    digest = hashlib.sha256(payload.token.encode()).hexdigest()
    token = await db.first(
        """SELECT user_id FROM password_reset_tokens
           WHERE token_hash = ? AND used_at IS NULL AND expires_at > ?""",
        (digest, now),
    )
    if token is None:
        raise HTTPException(status_code=400, detail="Token pemulihan tidak valid atau kedaluwarsa")

    results = await db.batch([
        (
            """UPDATE users SET password_hash = ?
               WHERE id = (
                   SELECT user_id FROM password_reset_tokens
                   WHERE token_hash = ? AND used_at IS NULL AND expires_at > ?
               )""",
            (hash_password(payload.new_password), digest, now),
        ),
        (
            """UPDATE password_reset_tokens SET used_at = ?
               WHERE token_hash = ? AND used_at IS NULL AND expires_at > ?""",
            (now, digest, now),
        ),
    ])
    if not results or int(results[0].meta.get("changes", 0)) != 1:
        raise HTTPException(status_code=400, detail="Token pemulihan tidak valid atau kedaluwarsa")
    return {"message": "Kata sandi berhasil diperbarui. Silakan masuk kembali."}
