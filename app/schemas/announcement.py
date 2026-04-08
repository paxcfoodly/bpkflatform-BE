"""
BPK Hub — Announcement Pydantic schemas for request/response.
"""
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class AnnouncementListItem(BaseModel):
    """Announcement item for list responses."""
    id: str
    title: str
    organization: str
    category: str | None = None
    status: str
    start_date: datetime | None = None
    end_date: datetime | None = None
    d_day: int | None = Field(None, description="D-Day 계산 값 (마감까지 남은 일수)")
    d_day_label: str | None = Field(None, description="D-Day 라벨 (D-3, D-7, 마감 등)")
    d_day_color: str | None = Field(None, description="D-Day 색상 (red, orange, gray, green)")
    view_count: int = 0
    is_scrapped: bool = False
    collected_at: datetime
    created_at: datetime

    model_config = {"from_attributes": True}


class AnnouncementDetail(BaseModel):
    """Full announcement detail response."""
    id: str
    title: str
    organization: str
    category: str | None = None
    content: str | None = None
    source_url: str
    status: str
    start_date: datetime | None = None
    end_date: datetime | None = None
    d_day: int | None = None
    d_day_label: str | None = None
    d_day_color: str | None = None
    view_count: int = 0
    is_scrapped: bool = False
    collected_at: datetime
    raw_data: dict[str, Any] | None = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class ScrapResponse(BaseModel):
    """Response for scrap toggle."""
    is_scrapped: bool
    message: str


class CollectionStatsResponse(BaseModel):
    """Response for manual collection trigger."""
    inserted: int
    skipped: int
    updated: int
    errors: int = 0


# ── Admin Request Schemas ────────────────────────────────────────────────────


class AnnouncementCreateRequest(BaseModel):
    """POST /api/admin/announcements — 공고 수동 등록."""

    title: str = Field(..., min_length=1, max_length=500, description="공고 제목")
    source_url: str = Field(..., min_length=1, max_length=1000, description="원문 URL (unique)")
    organization: str = Field(..., min_length=1, max_length=200, description="기관명")
    category: str | None = Field(None, max_length=100, description="분야")
    content: str | None = Field(None, description="공고 내용")
    status: str = Field("OPEN", description="상태 (OPEN, CLOSED, UPCOMING)")
    start_date: datetime | None = Field(None, description="접수 시작일")
    end_date: datetime | None = Field(None, description="접수 마감일")
    raw_data: dict[str, Any] | None = Field(None, description="원본 데이터")


class AnnouncementUpdateRequest(BaseModel):
    """PUT /api/admin/announcements/{id} — 공고 수정."""

    title: str | None = Field(None, max_length=500, description="공고 제목")
    organization: str | None = Field(None, max_length=200, description="기관명")
    category: str | None = Field(None, max_length=100, description="분야")
    content: str | None = Field(None, description="공고 내용")
    status: str | None = Field(None, description="상태 (OPEN, CLOSED, UPCOMING)")
    start_date: datetime | None = Field(None, description="접수 시작일")
    end_date: datetime | None = Field(None, description="접수 마감일")
