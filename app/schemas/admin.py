"""
BPK Hub — Admin Dashboard Schemas.
"""
from datetime import datetime

from pydantic import BaseModel, Field


class RecentInquiryItem(BaseModel):
    """최근 문의 항목."""

    id: str
    company_name: str | None = None
    inquiry_type: str
    status: str
    created_at: datetime

    model_config = {"from_attributes": True}


class DashboardSummary(BaseModel):
    """관리자 대시보드 통계 요약."""

    users_count: int
    inquiries_count: int
    products_count: int
    posts_count: int
    today_views: int
    recent_inquiries: list[RecentInquiryItem]

    model_config = {"from_attributes": True}


# ── Inquiry Admin Schemas ────────────────────────────────────────────────────


class InquiryListItem(BaseModel):
    """관리자 문의 목록 항목."""

    id: str
    type: str
    status: str
    name: str
    email: str
    phone: str
    company_name: str | None = None
    product_id: str | None = None
    title: str
    created_at: datetime
    processed_at: datetime | None = None

    model_config = {"from_attributes": True}


class InquiryDetailResponse(BaseModel):
    """관리자 문의 상세 응답."""

    id: str
    type: str
    status: str
    user_id: str | None = None
    name: str
    email: str
    phone: str
    company_name: str | None = None
    product_id: str | None = None
    title: str
    content: str
    privacy_agreed: bool
    equipment_model: str | None = None
    purchase_date: datetime | None = None
    admin_note: str | None = None
    processed_at: datetime | None = None
    processed_by: str | None = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class InquiryStatusUpdateRequest(BaseModel):
    """관리자 문의 상태 변경 요청."""

    status: str = Field(..., description="변경할 상태 (RECEIVED, IN_PROGRESS, COMPLETED, CANCELLED)")
    admin_note: str | None = Field(None, max_length=2000, description="관리자 메모")


# ── User Admin Schemas ───────────────────────────────────────────────────────


class AdminUserListItem(BaseModel):
    """관리자 회원 목록 항목."""

    id: str
    email: str
    name: str
    company_name: str | None = None
    role: str
    status: str
    email_verified: bool
    created_at: datetime
    last_login_at: datetime | None = None

    model_config = {"from_attributes": True}


class AdminUserStatusUpdate(BaseModel):
    """관리자 회원 상태 변경 요청."""

    status: str = Field(..., description="변경할 상태 (ACTIVE, SUSPENDED)")


class AdminUserRoleUpdate(BaseModel):
    """관리자 회원 역할 변경 요청."""

    role: str = Field(..., description="변경할 역할 (USER, ADMIN)")


# ── Community Admin Schemas ──────────────────────────────────────────────────


class AdminPostListItem(BaseModel):
    """관리자 게시글 목록 항목."""

    id: str
    board_type: str
    title: str
    author_name: str
    author_email: str
    status: str
    is_pinned: bool
    view_count: int
    like_count: int
    comment_count: int
    created_at: datetime

    model_config = {"from_attributes": True}


class AdminPostStatusUpdate(BaseModel):
    """관리자 게시글 상태 변경 요청."""

    status: str = Field(..., description="변경할 상태 (ACTIVE, HIDDEN, DELETED)")


class AdminPostPinUpdate(BaseModel):
    """관리자 게시글 공지 고정 요청."""

    is_pinned: bool
