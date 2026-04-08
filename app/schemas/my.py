"""
BPK Hub — 마이페이지 Pydantic Schemas
"""
from datetime import datetime

from pydantic import BaseModel, Field

from app.models.enums import (
    BoardType,
    InquiryStatus,
    InquiryType,
    ScrapTargetType,
)


# ── Summary ──────────────────────────────────────────────────────────────────

class MyPageSummary(BaseModel):
    """마이페이지 요약: 스크랩/문의/게시글/알림 건수."""
    scrap_count: int = 0
    inquiry_count: int = 0
    post_count: int = 0
    unread_notification_count: int = 0

    model_config = {"from_attributes": True}


# ── Scrap ────────────────────────────────────────────────────────────────────

class ScrapTargetInfo(BaseModel):
    """스크랩 대상 요약 정보."""
    id: str
    title: str
    type: str | None = None

    model_config = {"from_attributes": True}


class ScrapListItem(BaseModel):
    """스크랩 목록 아이템."""
    id: str
    target_type: ScrapTargetType
    target: ScrapTargetInfo | None = None
    created_at: datetime

    model_config = {"from_attributes": True}


# ── Inquiry ──────────────────────────────────────────────────────────────────

class MyInquiryListItem(BaseModel):
    """내 문의 목록 아이템."""
    id: str
    type: InquiryType
    status: InquiryStatus
    title: str
    created_at: datetime
    processed_at: datetime | None = None

    model_config = {"from_attributes": True}


class MyInquiryDetail(BaseModel):
    """내 문의 상세."""
    id: str
    type: InquiryType
    status: InquiryStatus
    title: str
    content: str
    product_id: str | None = None
    company_name: str | None = None
    equipment_model: str | None = None
    admin_note: str | None = None
    created_at: datetime
    processed_at: datetime | None = None

    model_config = {"from_attributes": True}


# ── Post ─────────────────────────────────────────────────────────────────────

class MyPostListItem(BaseModel):
    """내 게시글 목록 아이템."""
    id: str
    board_type: BoardType
    title: str
    view_count: int = 0
    like_count: int = 0
    comment_count: int = 0
    created_at: datetime

    model_config = {"from_attributes": True}


# ── Profile / Password / Account ─────────────────────────────────────────────

class ProfileUpdateRequest(BaseModel):
    """프로필 수정 요청."""
    name: str | None = Field(None, min_length=1, max_length=100, description="이름")
    phone: str | None = Field(None, max_length=20, description="전화번호")
    company_name: str | None = Field(None, max_length=100, description="회사명")


class ProfileResponse(BaseModel):
    """프로필 응답."""
    id: str
    email: str
    name: str
    phone: str | None = None
    company_name: str | None = None
    business_number: str | None = None
    profile_image_url: str | None = None
    created_at: datetime

    model_config = {"from_attributes": True}


class PasswordChangeRequest(BaseModel):
    """비밀번호 변경 요청."""
    current_password: str = Field(..., min_length=1, description="현재 비밀번호")
    new_password: str = Field(..., min_length=8, max_length=128, description="새 비밀번호")


class AccountDeleteRequest(BaseModel):
    """회원 탈퇴 요청."""
    password: str = Field(..., min_length=1, description="현재 비밀번호")
    reason: str | None = Field(None, max_length=500, description="탈퇴 사유")


# ── Notification Settings ────────────────────────────────────────────────────

class NotificationSettingsResponse(BaseModel):
    """알림 설정 응답."""
    email_notification: bool = True
    announcement_alert: bool = True
    price_alert: bool = False
    comment_reply_alert: bool = True
    inquiry_status_alert: bool = True

    model_config = {"from_attributes": True}


class NotificationSettingsUpdateRequest(BaseModel):
    """알림 설정 변경 요청."""
    email_notification: bool | None = None
    announcement_alert: bool | None = None
    price_alert: bool | None = None
    comment_reply_alert: bool | None = None
    inquiry_status_alert: bool | None = None
