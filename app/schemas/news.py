"""
BPK Hub — News Pydantic schemas for request/response.
"""
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


# ── Response schemas ─────────────────────────────────────────────────────────


class NewsListItem(BaseModel):
    """News item for list responses."""

    id: str
    type: str
    title: str
    summary: str | None = None
    thumbnail_url: str | None = None
    is_published: bool = False
    is_pinned: bool = False
    view_count: int = 0
    published_at: datetime | None = None
    created_at: datetime

    model_config = {"from_attributes": True}


class NewsDetailResponse(BaseModel):
    """Full news detail response."""

    id: str
    type: str
    title: str
    content: str
    summary: str | None = None
    thumbnail_url: str | None = None
    is_published: bool = False
    is_pinned: bool = False
    author_id: str | None = None
    view_count: int = 0
    published_at: datetime | None = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


# ── Request schemas ──────────────────────────────────────────────────────────


class NewsCreateRequest(BaseModel):
    """POST /api/admin/news — 뉴스/공지 등록."""

    type: str = Field(..., description="뉴스 유형 (NEWS, NOTICE)")
    title: str = Field(..., min_length=1, max_length=500, description="제목")
    content: str = Field(..., min_length=1, description="내용")
    summary: str | None = Field(None, max_length=500, description="요약")
    thumbnail_url: str | None = Field(None, max_length=500, description="썸네일 URL")
    is_published: bool = Field(False, description="발행 여부")
    is_pinned: bool = Field(False, description="상단 고정 여부")


class NewsUpdateRequest(BaseModel):
    """PUT /api/admin/news/{id} — 뉴스/공지 수정."""

    type: str | None = Field(None, description="뉴스 유형 (NEWS, NOTICE)")
    title: str | None = Field(None, max_length=500, description="제목")
    content: str | None = Field(None, description="내용")
    summary: str | None = Field(None, max_length=500, description="요약")
    thumbnail_url: str | None = Field(None, max_length=500, description="썸네일 URL")
    is_published: bool | None = Field(None, description="발행 여부")
    is_pinned: bool | None = Field(None, description="상단 고정 여부")
