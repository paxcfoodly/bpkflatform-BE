"""
BPK Hub — Auth Service (async CRUD + business logic)
"""
import logging
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    generate_secure_token,
    hash_password,
    verify_password,
)
from app.models.enums import UserStatus
from app.models.models import User
from app.schemas.auth import (
    ForgotPasswordRequest,
    LoginRequest,
    ResetPasswordRequest,
    SignupRequest,
)

logger = logging.getLogger("bpk.auth")
settings = get_settings()


class AuthError(Exception):
    """Custom auth error with HTTP status code."""

    def __init__(self, message: str, status_code: int = 400):
        self.message = message
        self.status_code = status_code
        super().__init__(message)


class AuthService:
    """인증 비즈니스 로직 — stateless, session 주입."""

    def __init__(self, db: AsyncSession):
        self.db = db

    # ── Helpers ───────────────────────────────────────────────────────────

    async def _get_user_by_email(self, email: str) -> User | None:
        result = await self.db.execute(
            select(User).where(User.email == email)
        )
        return result.scalar_one_or_none()

    async def _get_user_by_id(self, user_id: str) -> User | None:
        result = await self.db.execute(
            select(User).where(User.id == user_id)
        )
        return result.scalar_one_or_none()

    def _build_token_data(self, user: User) -> dict:
        return {
            "sub": user.id,
            "email": user.email,
            "role": user.role.value,
        }

    def _issue_tokens(self, user: User) -> dict:
        data = self._build_token_data(user)
        access = create_access_token(data)
        refresh = create_refresh_token(data)
        return {
            "access_token": access,
            "refresh_token": refresh,
            "token_type": "bearer",
            "expires_in": settings.JWT_ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        }

    # ── Signup ────────────────────────────────────────────────────────────

    async def signup(self, req: SignupRequest) -> tuple[User, str]:
        """Register a new user. Returns (user, email_verify_token)."""
        existing = await self._get_user_by_email(req.email)
        if existing:
            raise AuthError("이미 등록된 이메일입니다.", 409)

        verify_token = generate_secure_token()
        user = User(
            email=req.email,
            password_hash=hash_password(req.password),
            name=req.name,
            phone=req.phone,
            company_name=req.company_name,
            business_number=req.business_number,
            status=UserStatus.PENDING,
            email_verified=False,
            email_verify_token=verify_token,
            email_verify_expires=datetime.now(timezone.utc) + timedelta(hours=24),
        )
        self.db.add(user)
        await self.db.flush()
        logger.info("User signed up: %s (id=%s)", user.email, user.id)
        return user, verify_token

    # ── Email Verification ────────────────────────────────────────────────

    async def verify_email(self, token: str) -> User:
        """Verify email address with token. Activates account."""
        result = await self.db.execute(
            select(User).where(User.email_verify_token == token)
        )
        user = result.scalar_one_or_none()

        if not user:
            raise AuthError("유효하지 않은 인증 토큰입니다.", 400)

        if user.email_verify_expires and user.email_verify_expires.replace(
            tzinfo=timezone.utc
        ) < datetime.now(timezone.utc):
            raise AuthError("인증 토큰이 만료되었습니다. 재발송을 요청해주세요.", 400)

        user.email_verified = True
        user.email_verify_token = None
        user.email_verify_expires = None
        user.status = UserStatus.ACTIVE
        await self.db.flush()
        logger.info("Email verified: %s", user.email)
        return user

    # ── Login ─────────────────────────────────────────────────────────────

    async def login(self, req: LoginRequest) -> tuple[User, dict]:
        """Authenticate and issue tokens. Returns (user, tokens)."""
        user = await self._get_user_by_email(req.email)
        if not user:
            raise AuthError("이메일 또는 비밀번호가 올바르지 않습니다.", 401)

        # Account lock check
        if user.locked_until and user.locked_until.replace(
            tzinfo=timezone.utc
        ) > datetime.now(timezone.utc):
            remaining = (
                user.locked_until.replace(tzinfo=timezone.utc) - datetime.now(timezone.utc)
            ).seconds // 60
            raise AuthError(
                f"계정이 잠겨 있습니다. {remaining}분 후 다시 시도해주세요.",
                423,
            )

        # Status check
        if user.status == UserStatus.SUSPENDED:
            raise AuthError("정지된 계정입니다. 관리자에게 문의하세요.", 403)
        if user.status == UserStatus.WITHDRAWN:
            raise AuthError("탈퇴한 계정입니다.", 403)

        # Password verification
        if not verify_password(req.password, user.password_hash):
            user.login_fail_count = (user.login_fail_count or 0) + 1
            if user.login_fail_count >= settings.ACCOUNT_LOCK_MAX_ATTEMPTS:
                user.locked_until = datetime.now(timezone.utc) + timedelta(
                    minutes=settings.ACCOUNT_LOCK_MINUTES
                )
                user.login_fail_count = 0
                await self.db.commit()
                logger.warning("Account locked: %s", user.email)
                raise AuthError(
                    f"로그인 {settings.ACCOUNT_LOCK_MAX_ATTEMPTS}회 실패로 계정이 "
                    f"{settings.ACCOUNT_LOCK_MINUTES}분간 잠겼습니다.",
                    423,
                )
            await self.db.commit()
            raise AuthError("이메일 또는 비밀번호가 올바르지 않습니다.", 401)

        # Success — reset fail count and record login time
        user.login_fail_count = 0
        user.locked_until = None
        user.last_login_at = datetime.now(timezone.utc)

        tokens = self._issue_tokens(user)
        user.refresh_token = tokens["refresh_token"]
        await self.db.flush()
        logger.info("User logged in: %s", user.email)
        return user, tokens

    # ── Refresh ───────────────────────────────────────────────────────────

    async def refresh_token(self, refresh_token_str: str) -> tuple[User, dict]:
        """Validate refresh token and issue new pair."""
        try:
            payload = decode_token(refresh_token_str)
        except Exception:
            raise AuthError("유효하지 않은 리프레시 토큰입니다.", 401)

        if payload.get("type") != "refresh":
            raise AuthError("유효하지 않은 리프레시 토큰입니다.", 401)

        user = await self._get_user_by_id(payload["sub"])
        if not user:
            raise AuthError("사용자를 찾을 수 없습니다.", 401)

        # Verify stored refresh token matches (single-session enforcement)
        if user.refresh_token != refresh_token_str:
            raise AuthError("리프레시 토큰이 무효화되었습니다.", 401)

        tokens = self._issue_tokens(user)
        user.refresh_token = tokens["refresh_token"]
        await self.db.flush()
        logger.info("Token refreshed: %s", user.email)
        return user, tokens

    # ── Logout ────────────────────────────────────────────────────────────

    async def logout(self, user_id: str) -> None:
        """Invalidate refresh token."""
        user = await self._get_user_by_id(user_id)
        if user:
            user.refresh_token = None
            await self.db.flush()
            logger.info("User logged out: %s", user.email)

    # ── Forgot Password ──────────────────────────────────────────────────

    async def forgot_password(self, req: ForgotPasswordRequest) -> str | None:
        """Generate reset token. Returns token if user exists, None otherwise.
        (Always returns success to the caller to prevent email enumeration.)"""
        user = await self._get_user_by_email(req.email)
        if not user:
            return None

        reset_token = generate_secure_token()
        user.reset_password_token = reset_token
        user.reset_password_expires = datetime.now(timezone.utc) + timedelta(hours=1)
        await self.db.flush()
        logger.info("Password reset requested: %s", user.email)
        return reset_token

    # ── Reset Password ────────────────────────────────────────────────────

    async def reset_password(self, req: ResetPasswordRequest) -> User:
        """Reset password using token."""
        result = await self.db.execute(
            select(User).where(User.reset_password_token == req.token)
        )
        user = result.scalar_one_or_none()

        if not user:
            raise AuthError("유효하지 않은 재설정 토큰입니다.", 400)

        if user.reset_password_expires and user.reset_password_expires.replace(
            tzinfo=timezone.utc
        ) < datetime.now(timezone.utc):
            raise AuthError("재설정 토큰이 만료되었습니다.", 400)

        user.password_hash = hash_password(req.new_password)
        user.reset_password_token = None
        user.reset_password_expires = None
        user.refresh_token = None  # Force re-login
        user.login_fail_count = 0
        user.locked_until = None
        await self.db.flush()
        logger.info("Password reset completed: %s", user.email)
        return user
