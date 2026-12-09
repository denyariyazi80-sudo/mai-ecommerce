from datetime import date, datetime, timedelta, timezone
import hashlib
import re
import secrets
import smtplib
import logging

import httpx
from email.message import EmailMessage
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db import get_db
from app.dependencies import get_current_user
from app.models import PasswordResetToken, ReferralAttribution, ReferralCode, SellerApplication, User
from app.seller_legal_models import SellerLegalProfile
from app.schemas import LoginRequest, RegisterRequest, TokenResponse, UserResponse
from app.security import create_access_token, hash_password, verify_password

router = APIRouter(prefix="/auth", tags=["authentication"])



RESET_MESSAGE = "Jika email terdaftar, instruksi pemulihan kata sandi akan dikirim."


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ForgotPasswordResponse(BaseModel):
    message: str
    development_token: str | None = None


class ResetPasswordRequest(BaseModel):
    token: str = Field(min_length=32, max_length=256)
    new_password: str = Field(min_length=10, max_length=128)


async def _send_reset_email(email: str, token: str) -> None:
    subject = "Pemulihan Kata Sandi RAMEIN"
    body = f"Token pemulihan RAMEIN: {token}\\nBerlaku 30 menit dan hanya dapat digunakan satu kali."
    if settings.cloudflare_workers:
        if not settings.email_api_key or not settings.email_from:
            raise RuntimeError("EMAIL_API_KEY and EMAIL_FROM are required for Cloudflare Workers")
        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.post(
                "https://api.resend.com/emails",
                headers={"Authorization": f"Bearer {settings.email_api_key}"},
                json={"from": settings.email_from, "to": [email], "subject": subject, "text": body},
            )
            response.raise_for_status()
        return

    if not settings.smtp_host or not settings.smtp_from_email:
        raise RuntimeError("SMTP is not configured")
    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = settings.smtp_from_email
    message["To"] = email
    message.set_content(body)
    with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=15) as smtp:
        smtp.starttls()
        if settings.smtp_username:
            smtp.login(settings.smtp_username, settings.smtp_password or "")
        smtp.send_message(message)


@router.post("/forgot-password", response_model=ForgotPasswordResponse)
async def forgot_password(payload: ForgotPasswordRequest, db: Session = Depends(get_db)):
    email = str(payload.email).strip().lower()
    user = db.scalar(select(User).where(User.email == email))
    if not user:
        return ForgotPasswordResponse(message=RESET_MESSAGE)
    now = datetime.now(timezone.utc)
    db.execute(update(PasswordResetToken).where(
        PasswordResetToken.user_id == user.id, PasswordResetToken.used_at.is_(None)
    ).values(used_at=now))
    raw_token = secrets.token_urlsafe(32)
    db.add(PasswordResetToken(
        user_id=user.id,
        token_hash=hashlib.sha256(raw_token.encode()).hexdigest(),
        expires_at=now + timedelta(minutes=30),
    ))
    db.commit()
    if settings.app_env.lower() == "development":
        return ForgotPasswordResponse(message=RESET_MESSAGE, development_token=raw_token)
    try:
        await _send_reset_email(email, raw_token)
    except Exception:
        logging.getLogger(__name__).exception("Password reset email delivery failed")
        # Revoke the token if delivery failed so no unusable reset token remains active.
        db.execute(update(PasswordResetToken).where(
            PasswordResetToken.token_hash == hashlib.sha256(raw_token.encode()).hexdigest(),
            PasswordResetToken.used_at.is_(None),
        ).values(used_at=datetime.now(timezone.utc)))
        db.commit()
    return ForgotPasswordResponse(message=RESET_MESSAGE)


@router.post("/reset-password")
def reset_password(payload: ResetPasswordRequest, db: Session = Depends(get_db)):
    now = datetime.now(timezone.utc)
    digest = hashlib.sha256(payload.token.encode()).hexdigest()
    record = db.scalar(select(PasswordResetToken).where(
        PasswordResetToken.token_hash == digest,
        PasswordResetToken.used_at.is_(None),
        PasswordResetToken.expires_at > now,
    ))
    if not record:
        raise HTTPException(status_code=400, detail="Token pemulihan tidak valid atau kedaluwarsa")
    expires_at = record.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at <= now:
        raise HTTPException(status_code=400, detail="Token pemulihan tidak valid atau kedaluwarsa")
    user = db.get(User, record.user_id)
    if not user or user.status != "active":
        raise HTTPException(status_code=400, detail="Token pemulihan tidak valid atau kedaluwarsa")
    user.password_hash = hash_password(payload.new_password)
    record.used_at = now
    db.execute(update(PasswordResetToken).where(
        PasswordResetToken.user_id == user.id, PasswordResetToken.used_at.is_(None)
    ).values(used_at=now))
    db.commit()
    return {"message": "Kata sandi berhasil diperbarui. Silakan masuk kembali."}


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    normalized_email = str(payload.email).strip().lower()
    if db.scalar(select(User).where(User.email == normalized_email)):
        raise HTTPException(status_code=409, detail="Email sudah terdaftar")

    # Keep the username field optional for older API clients while still
    # assigning every account a unique, URL-safe username.
    if payload.username:
        normalized_username = payload.username.strip().lower()
        if db.scalar(select(User).where(User.username == normalized_username)):
            raise HTTPException(status_code=409, detail="Username sudah digunakan")
    else:
        base_username = re.sub(r"[^a-z0-9_]", "", normalized_email.split("@", 1)[0])[:24]
        if len(base_username) < 4:
            base_username = f"user{uuid4().hex[:8]}"
        normalized_username = base_username
        suffix = 1
        while db.scalar(select(User.id).where(User.username == normalized_username)):
            normalized_username = f"{base_username[:27]}{suffix}"
            suffix += 1

    referrer_code = None
    if payload.referral_code:
        referrer_code = db.scalar(
            select(ReferralCode).where(
                ReferralCode.code == payload.referral_code.strip().upper(),
                ReferralCode.is_active.is_(True),
            )
        )
        if referrer_code is None:
            raise HTTPException(status_code=422, detail="Referral code is invalid or inactive")

    user = User(
        email=normalized_email,
        username=normalized_username,
        full_name=payload.full_name.strip(),
        phone=payload.phone.strip(),
        birth_date=payload.birth_date,
        gender=payload.gender,
        password_hash=hash_password(payload.password),
        role="buyer",
        status="active",
    )
    db.add(user)
    db.flush()

    if payload.account_type == "seller":
        application = SellerApplication(
            user_id=user.id,
            business_name=payload.business_name.strip(),
            contact_phone=payload.phone.strip(),
            description="",
            store_name=payload.store_name.strip(),
            product_categories=", ".join(payload.product_categories),
            mall_opt_in=payload.mall_opt_in,
            homepage_ads_opt_in=payload.homepage_ads_opt_in,
            game_promotion_opt_in=payload.game_promotion_opt_in,
            event_interests=", ".join(payload.event_interests),
            status="pending",
        )
        db.add(application)
        db.add(SellerLegalProfile(
            user_id=user.id,
            nib_number=payload.nib_number,
            business_entity_type=payload.business_entity_type,
            kbli_code=payload.kbli_code,
            business_address=payload.business_address,
        ))

    own_code = ReferralCode(user_id=user.id, code=f"MAI{uuid4().hex[:10].upper()}")
    db.add(own_code)
    if referrer_code:
        db.add(ReferralAttribution(
            referrer_user_id=referrer_code.user_id,
            referred_user_id=user.id,
            referral_code=referrer_code.code,
        ))
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        duplicate_email = db.scalar(select(User).where(User.email == normalized_email))
        duplicate_username = db.scalar(select(User).where(User.username == normalized_username))
        if duplicate_email:
            raise HTTPException(status_code=409, detail="Email sudah terdaftar")
        if duplicate_username:
            raise HTTPException(status_code=409, detail="Username sudah digunakan")
        raise
    db.refresh(user)

    token = create_access_token(str(user.id))
    return TokenResponse(access_token=token, user=UserResponse.model_validate(user))


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    identifier = (payload.username or str(payload.email or "")).strip().lower()
    user = db.scalar(select(User).where(User.username == identifier))
    # Backward compatibility for clients that still send an email during rollout.
    if user is None and "@" in identifier:
        user = db.scalar(select(User).where(User.email == identifier))
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Username atau password salah")
    if user.status != "active":
        raise HTTPException(status_code=403, detail="Account is not active")

    token = create_access_token(str(user.id))
    return TokenResponse(access_token=token, user=UserResponse.model_validate(user))


@router.get("/me", response_model=UserResponse)
def get_my_profile(current_user: User = Depends(get_current_user)):
    return current_user
