"""
BPK Hub — Product Request/Response Schemas (Pydantic v2)
"""
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, Field, field_validator


# ── Nested ───────────────────────────────────────────────────────────────────


class CategoryResponse(BaseModel):
    """카테고리 요약 정보."""
    id: str
    name: str
    slug: str
    description: str | None = None
    image_url: str | None = None
    sort_order: int = 0
    product_count: int = 0

    model_config = {"from_attributes": True}


class ProductImageResponse(BaseModel):
    """제품 이미지 응답."""
    id: str
    url: str
    alt_text: str | None = None
    sort_order: int = 0

    model_config = {"from_attributes": True}


# ── Request Schemas ──────────────────────────────────────────────────────────


class ProductCreateRequest(BaseModel):
    """제품 등록 요청 (Admin)."""
    category_id: str
    name: str = Field(min_length=1, max_length=200)
    slug: str = Field(min_length=1, max_length=200)
    subtitle: str | None = Field(default=None, max_length=500)
    description: str = Field(min_length=1)
    thumbnail_url: str | None = Field(default=None, max_length=500)
    status: str = Field(default="DRAFT")
    specs: dict | None = None
    video_url: str | None = Field(default=None, max_length=500)
    price: Decimal | None = None
    price_label: str | None = Field(default=None, max_length=100)
    ai_keywords: list[str] | None = None
    sort_order: int = 0
    images: list[dict] | None = None  # [{"url": "...", "alt_text": "..."}]

    @field_validator("status")
    @classmethod
    def validate_status(cls, v: str) -> str:
        allowed = {"DRAFT", "ACTIVE", "INACTIVE"}
        if v not in allowed:
            raise ValueError(f"status must be one of {allowed}")
        return v

    @field_validator("slug")
    @classmethod
    def validate_slug(cls, v: str) -> str:
        import re
        if not re.match(r"^[a-z0-9]+(?:-[a-z0-9]+)*$", v):
            raise ValueError("slug은 소문자, 숫자, 하이픈만 허용됩니다.")
        return v


class ProductUpdateRequest(BaseModel):
    """제품 수정 요청 (Admin)."""
    category_id: str | None = None
    name: str | None = Field(default=None, max_length=200)
    slug: str | None = Field(default=None, max_length=200)
    subtitle: str | None = Field(default=None, max_length=500)
    description: str | None = None
    thumbnail_url: str | None = Field(default=None, max_length=500)
    status: str | None = None
    specs: dict | None = None
    video_url: str | None = Field(default=None, max_length=500)
    price: Decimal | None = None
    price_label: str | None = Field(default=None, max_length=100)
    ai_keywords: list[str] | None = None
    sort_order: int | None = None
    images: list[dict] | None = None

    @field_validator("status")
    @classmethod
    def validate_status(cls, v: str | None) -> str | None:
        if v is None:
            return v
        allowed = {"DRAFT", "ACTIVE", "INACTIVE"}
        if v not in allowed:
            raise ValueError(f"status must be one of {allowed}")
        return v

    @field_validator("slug")
    @classmethod
    def validate_slug(cls, v: str | None) -> str | None:
        if v is None:
            return v
        import re
        if not re.match(r"^[a-z0-9]+(?:-[a-z0-9]+)*$", v):
            raise ValueError("slug은 소문자, 숫자, 하이픈만 허용됩니다.")
        return v


# ── Response Schemas ─────────────────────────────────────────────────────────


class ProductListItem(BaseModel):
    """제품 목록 아이템 (요약)."""
    id: str
    name: str
    slug: str
    subtitle: str | None = None
    thumbnail_url: str | None = None
    status: str
    category_id: str
    category_name: str | None = None
    price: Decimal | None = None
    price_label: str | None = None
    view_count: int = 0
    created_at: datetime

    model_config = {"from_attributes": True}


class ProductDetailResponse(BaseModel):
    """제품 상세 응답."""
    id: str
    name: str
    slug: str
    subtitle: str | None = None
    description: str
    thumbnail_url: str | None = None
    status: str
    category: CategoryResponse
    specs: dict | None = None
    video_url: str | None = None
    price: Decimal | None = None
    price_label: str | None = None
    ai_keywords: list[str] | None = None
    view_count: int = 0
    sort_order: int = 0
    author_id: str
    images: list[ProductImageResponse] = []
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}
