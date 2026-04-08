"""
BPK Hub — Auth Request/Response Schemas (Pydantic v2)
"""
from datetime import datetime

from pydantic import BaseModel, EmailStr, Field, field_validator


# ── Request Schemas ──────────────────────────────────────────────────────────


class SignupRequest(BaseModel):
    """회원가입 요청."""
    email: EmailStr
    password: str = Field(min_length=8, max_length=100)
    name: str = Field(min_length=2, max_length=100)
    phone: str | None = Field(default=None, max_length=20)
    company_name: str | None = Field(default=None, max_length=100)
    business_number: str | None = Field(default=None, max_length=20)

    @field_validator("password")
    @classmethod
    def validate_password_strength(cls, v: str) -> str:
        """비밀번호 강도 검증: 영문, 숫자, 특수문자 포함."""
        has_letter = any(c.isalpha() for c in v)
        has_digit = any(c.isdigit() for c in v)
        has_special = any(not c.isalnum() for c in v)
        if not (has_letter and has_digit and has_special):
            raise ValueError(
                "비밀번호는 영문, 숫자, 특수문자를 모두 포함해야 합니다."
            )
        return v


class LoginRequest(BaseModel):
    """로그인 요청."""
    email: EmailStr
    password: str


class RefreshRequest(BaseModel):
    """토큰 갱신 요청."""
    refresh_token: str


class ForgotPasswordRequest(BaseModel):
    """비밀번호 재설정 요청 (이메일 발송)."""
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    """비밀번호 재설정 실행."""
    token: str
    new_password: str = Field(min_length=8, max_length=100)

    @field_validator("new_password")
    @classmethod
    def validate_password_strength(cls, v: str) -> str:
        has_letter = any(c.isalpha() for c in v)
        has_digit = any(c.isdigit() for c in v)
        has_special = any(not c.isalnum() for c in v)
        if not (has_letter and has_digit and has_special):
            raise ValueError(
                "비밀번호는 영문, 숫자, 특수문자를 모두 포함해야 합니다."
            )
        return v


# ── Response Schemas ─────────────────────────────────────────────────────────


class UserResponse(BaseModel):
    """사용자 기본 정보."""
    id: str
    email: str
    name: str
    phone: str | None = None
    company_name: str | None = None
    role: str
    status: str
    email_verified: bool
    profile_image_url: str | None = None
    created_at: datetime

    model_config = {"from_attributes": True}


class TokenResponse(BaseModel):
    """JWT 토큰 쌍."""
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int  # seconds


class LoginResponse(BaseModel):
    """로그인 응답 (유저 + 토큰)."""
    user: UserResponse
    tokens: TokenResponse


class SignupResponse(BaseModel):
    """회원가입 응답."""
    user: UserResponse
    message: str = "회원가입이 완료되었습니다. 이메일 인증을 진행해주세요."


class MessageResponse(BaseModel):
    """단순 메시지 응답."""
    message: str
