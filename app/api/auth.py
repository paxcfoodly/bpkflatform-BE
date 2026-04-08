"""
BPK Hub — Auth API Endpoints
POST /api/auth/signup
GET  /api/auth/verify-email
POST /api/auth/login
POST /api/auth/refresh
POST /api/auth/logout
POST /api/auth/forgot-password
POST /api/auth/reset-password
"""
import logging

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.limiter import limiter
from app.middleware.auth import get_current_user
from app.schemas.auth import (
    ForgotPasswordRequest,
    LoginRequest,
    LoginResponse,
    MessageResponse,
    RefreshRequest,
    ResetPasswordRequest,
    SignupRequest,
    SignupResponse,
    TokenResponse,
    UserResponse,
)
from app.schemas.common import SuccessResponse
from app.services.auth_service import AuthError, AuthService
from app.services.email_service import (
    send_password_reset_email,
    send_verification_email,
)

logger = logging.getLogger("bpk.auth.api")
router = APIRouter(prefix="/api/auth", tags=["Auth"])


def _handle_auth_error(e: AuthError) -> None:
    """Convert AuthError to HTTPException."""
    raise HTTPException(status_code=e.status_code, detail=e.message)


# ── POST /api/auth/signup ────────────────────────────────────────────────────


@router.post(
    "/signup",
    response_model=SuccessResponse[SignupResponse],
    status_code=201,
    summary="회원가입",
    description="이메일 기반 회원가입. 인증 이메일이 자동 발송됩니다.",
)
@limiter.limit("5/minute")
async def signup(request: Request, req: SignupRequest, db: AsyncSession = Depends(get_db)):
    try:
        svc = AuthService(db)
        user, verify_token = await svc.signup(req)

        # Send verification email (fire-and-forget, don't fail signup)
        try:
            await send_verification_email(user.email, verify_token)
        except Exception as email_err:
            logger.error("Failed to send verification email: %s", email_err)

        return SuccessResponse(
            data=SignupResponse(user=UserResponse.model_validate(user))
        )
    except AuthError as e:
        _handle_auth_error(e)


# ── GET /api/auth/verify-email ────────────────────────────────────────────────


@router.get(
    "/verify-email",
    response_model=SuccessResponse[MessageResponse],
    summary="이메일 인증",
    description="회원가입 시 발송된 인증 링크를 통해 이메일을 인증합니다.",
)
async def verify_email(
    token: str = Query(..., description="이메일 인증 토큰"),
    db: AsyncSession = Depends(get_db),
):
    try:
        svc = AuthService(db)
        await svc.verify_email(token)
        return SuccessResponse(
            data=MessageResponse(message="이메일 인증이 완료되었습니다.")
        )
    except AuthError as e:
        _handle_auth_error(e)


# ── POST /api/auth/login ─────────────────────────────────────────────────────


@router.post(
    "/login",
    response_model=SuccessResponse[LoginResponse],
    summary="로그인",
    description="이메일/비밀번호로 로그인. Access + Refresh 토큰을 발급합니다.",
)
@limiter.limit("10/minute")
async def login(request: Request, req: LoginRequest, db: AsyncSession = Depends(get_db)):
    try:
        svc = AuthService(db)
        user, tokens = await svc.login(req)
        return SuccessResponse(
            data=LoginResponse(
                user=UserResponse.model_validate(user),
                tokens=TokenResponse(**tokens),
            )
        )
    except AuthError as e:
        _handle_auth_error(e)


# ── POST /api/auth/refresh ───────────────────────────────────────────────────


@router.post(
    "/refresh",
    response_model=SuccessResponse[TokenResponse],
    summary="토큰 갱신",
    description="Refresh Token으로 새 Access/Refresh Token 쌍을 발급합니다.",
)
async def refresh(req: RefreshRequest, db: AsyncSession = Depends(get_db)):
    try:
        svc = AuthService(db)
        _, tokens = await svc.refresh_token(req.refresh_token)
        return SuccessResponse(data=TokenResponse(**tokens))
    except AuthError as e:
        _handle_auth_error(e)


# ── POST /api/auth/logout ────────────────────────────────────────────────────


@router.post(
    "/logout",
    response_model=SuccessResponse[MessageResponse],
    summary="로그아웃",
    description="Refresh Token을 무효화합니다.",
)
async def logout(
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    svc = AuthService(db)
    await svc.logout(current_user["id"])
    return SuccessResponse(
        data=MessageResponse(message="로그아웃되었습니다.")
    )


# ── POST /api/auth/forgot-password ───────────────────────────────────────────


@router.post(
    "/forgot-password",
    response_model=SuccessResponse[MessageResponse],
    summary="비밀번호 재설정 요청",
    description="등록된 이메일로 비밀번호 재설정 링크를 발송합니다.",
)
@limiter.limit("3/minute")
async def forgot_password(
    request: Request, req: ForgotPasswordRequest, db: AsyncSession = Depends(get_db)
):
    svc = AuthService(db)
    reset_token = await svc.forgot_password(req)

    # Send email only if user exists (but always return success)
    if reset_token:
        try:
            await send_password_reset_email(req.email, reset_token)
        except Exception as email_err:
            logger.error("Failed to send reset email: %s", email_err)

    return SuccessResponse(
        data=MessageResponse(
            message="등록된 이메일이라면 비밀번호 재설정 링크가 발송됩니다."
        )
    )


# ── POST /api/auth/reset-password ────────────────────────────────────────────


@router.post(
    "/reset-password",
    response_model=SuccessResponse[MessageResponse],
    summary="비밀번호 재설정",
    description="재설정 토큰과 새 비밀번호로 비밀번호를 변경합니다.",
)
@limiter.limit("5/minute")
async def reset_password(
    request: Request, req: ResetPasswordRequest, db: AsyncSession = Depends(get_db)
):
    try:
        svc = AuthService(db)
        await svc.reset_password(req)
        return SuccessResponse(
            data=MessageResponse(message="비밀번호가 재설정되었습니다. 새 비밀번호로 로그인해주세요.")
        )
    except AuthError as e:
        _handle_auth_error(e)


# ── GET /api/auth/me ──────────────────────────────────────────────────────────


@router.get(
    "/me",
    response_model=SuccessResponse[UserResponse],
    summary="내 정보 조회",
    description="로그인한 사용자의 정보를 반환합니다.",
)
async def get_me(
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    svc = AuthService(db)
    user = await svc._get_user_by_id(current_user["id"])
    if not user:
        raise HTTPException(status_code=404, detail="사용자를 찾을 수 없습니다.")
    return SuccessResponse(data=UserResponse.model_validate(user))
