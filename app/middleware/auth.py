"""
BPK Hub — Authentication dependencies.
"""
from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

import jwt as pyjwt

from app.core.config import get_settings
from app.core.security import decode_token

settings = get_settings()
security_scheme = HTTPBearer(auto_error=False)


async def get_current_user_optional(
    credentials: Annotated[
        HTTPAuthorizationCredentials | None,
        Depends(security_scheme),
    ] = None,
) -> dict | None:
    """Extract user from JWT if present. Returns None for anonymous."""
    if credentials is None:
        return None
    try:
        payload = decode_token(credentials.credentials)
        if payload.get("type") != "access":
            return None
        return {
            "id": payload["sub"],
            "email": payload.get("email"),
            "role": payload.get("role", "USER"),
        }
    except pyjwt.PyJWTError:
        return None


async def get_current_user(
    credentials: Annotated[
        HTTPAuthorizationCredentials | None,
        Depends(security_scheme),
    ] = None,
) -> dict:
    """Require authenticated user. Raises 401 if not."""
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="인증 토큰이 필요합니다.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    try:
        payload = decode_token(credentials.credentials)
        if payload.get("type") != "access":
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="유효하지 않은 토큰입니다.",
            )
        return {
            "id": payload["sub"],
            "email": payload.get("email"),
            "role": payload.get("role", "USER"),
        }
    except pyjwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="인증 토큰이 만료되었습니다.",
        )
    except pyjwt.PyJWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="유효하지 않은 토큰입니다.",
        )


async def require_admin(
    user: Annotated[dict, Depends(get_current_user)],
) -> dict:
    """Require ADMIN or SUPER_ADMIN role."""
    if user["role"] not in ("ADMIN", "SUPER_ADMIN"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="관리자 권한이 필요합니다.",
        )
    return user
