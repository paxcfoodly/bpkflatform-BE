"""
BPK Hub — Auth-specific Email Templates & Senders
"""
import logging

from app.core.config import get_settings
from app.services.email import send_email

logger = logging.getLogger("bpk.auth.email")
settings = get_settings()


async def send_verification_email(email: str, token: str) -> None:
    """Send email verification link."""
    verify_url = f"{settings.FRONTEND_URL}/auth/verify?token={token}"
    html = f"""
    <div style="font-family: 'Pretendard', sans-serif; max-width: 600px; margin: 0 auto;">
        <h2 style="color: #1a1a1a;">BPK Hub 이메일 인증</h2>
        <p>안녕하세요! BPK Hub 회원가입을 환영합니다.</p>
        <p>아래 버튼을 클릭하여 이메일 인증을 완료해주세요.</p>
        <a href="{verify_url}"
           style="display: inline-block; padding: 12px 32px; background: #2563eb;
                  color: #fff; text-decoration: none; border-radius: 8px;
                  margin: 16px 0; font-weight: 600;">
            이메일 인증하기
        </a>
        <p style="color: #666; font-size: 14px;">
            이 링크는 24시간 동안 유효합니다.<br>
            본인이 요청하지 않았다면 이 메일을 무시하세요.
        </p>
    </div>
    """
    result = await send_email(email, "[BPK Hub] 이메일 인증을 완료해주세요", html)
    if result:
        logger.info("Verification email sent to %s", email)
    else:
        logger.warning("Verification email NOT sent to %s (Resend key missing?)", email)


async def send_password_reset_email(email: str, token: str) -> None:
    """Send password reset link."""
    reset_url = f"{settings.FRONTEND_URL}/auth/reset-password?token={token}"
    html = f"""
    <div style="font-family: 'Pretendard', sans-serif; max-width: 600px; margin: 0 auto;">
        <h2 style="color: #1a1a1a;">BPK Hub 비밀번호 재설정</h2>
        <p>비밀번호 재설정을 요청하셨습니다.</p>
        <p>아래 버튼을 클릭하여 새 비밀번호를 설정해주세요.</p>
        <a href="{reset_url}"
           style="display: inline-block; padding: 12px 32px; background: #2563eb;
                  color: #fff; text-decoration: none; border-radius: 8px;
                  margin: 16px 0; font-weight: 600;">
            비밀번호 재설정
        </a>
        <p style="color: #666; font-size: 14px;">
            이 링크는 1시간 동안 유효합니다.<br>
            본인이 요청하지 않았다면 이 메일을 무시하세요.
        </p>
    </div>
    """
    result = await send_email(email, "[BPK Hub] 비밀번호를 재설정해주세요", html)
    if result:
        logger.info("Password reset email sent to %s", email)
    else:
        logger.warning("Password reset email NOT sent to %s (Resend key missing?)", email)
