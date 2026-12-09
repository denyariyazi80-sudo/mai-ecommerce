"""Authentication dependency for D1-native route modules."""
from __future__ import annotations

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.d1 import D1Database, get_d1
from app.security import decode_access_token

_bearer = HTTPBearer(auto_error=False)


async def get_current_user_d1(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    db: D1Database = Depends(get_d1),
) -> dict:
    if credentials is None:
        raise HTTPException(status_code=401, detail="Valid bearer token required")
    try:
        user_id = int(decode_access_token(credentials.credentials))
    except (jwt.InvalidTokenError, TypeError, ValueError) as exc:
        raise HTTPException(status_code=401, detail="Valid bearer token required") from exc
    user = await db.first(
        "SELECT id, email, username, full_name, role, status, phone FROM users WHERE id = ?",
        (user_id,),
    )
    if user is None or user["status"] != "active":
        raise HTTPException(status_code=401, detail="Valid bearer token required")
    return user
