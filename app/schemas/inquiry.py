"""
BPK Hub — Inquiry request/response schemas.
Covers: 견적 요청 (QUOTE), 1:1 문의 (CONTACT), A/S 신청 (AS).
"""
from datetime import datetime

from pydantic import BaseModel, Field, EmailStr


# ── Request schemas ──────────────────────────────────────────────────────────


class EstimateRequest(BaseModel):
    """POST /api/inquiries/estimate — 견적 요청."""

    company_name: str = Field(..., min_length=1, max_length=100, description="회사명")
    name: str = Field(..., min_length=1, max_length=100, description="담당자명")
    phone: str = Field(..., min_length=9, max_length=20, description="연락처")
    email: EmailStr = Field(..., description="이메일")
    product_id: str | None = Field(None, max_length=30, description="관심 장비 ID")
    equipment_interest: str | None = Field(None, max_length=200, description="관심 장비명 (자유입력)")
    title: str = Field(..., min_length=1, max_length=200, description="문의 제목")
    content: str = Field(..., min_length=10, max_length=5000, description="문의 내용")
    privacy_agreed: bool = Field(..., description="개인정보 수집 동의")


class ContactRequest(BaseModel):
    """POST /api/inquiries/contact — 1:1 문의."""

    name: str = Field(..., min_length=1, max_length=100, description="이름")
    phone: str = Field(..., min_length=9, max_length=20, description="연락처")
    email: EmailStr = Field(..., description="이메일")
    company_name: str | None = Field(None, max_length=100, description="회사명 (선택)")
    title: str = Field(..., min_length=1, max_length=200, description="문의 제목")
    content: str = Field(..., min_length=10, max_length=5000, description="문의 내용")
    privacy_agreed: bool = Field(..., description="개인정보 수집 동의")


class ASRequest(BaseModel):
    """POST /api/inquiries/as — A/S 신청."""

    name: str = Field(..., min_length=1, max_length=100, description="이름")
    phone: str = Field(..., min_length=9, max_length=20, description="연락처")
    email: EmailStr = Field(..., description="이메일")
    company_name: str | None = Field(None, max_length=100, description="회사명 (선택)")
    equipment_model: str = Field(..., min_length=1, max_length=100, description="장비명/모델명")
    purchase_date: str | None = Field(None, description="구매 연도 (예: 2023)")
    symptom: str = Field(..., min_length=10, max_length=5000, description="증상/문의 내용")
    preferred_visit_date: str | None = Field(None, description="희망 방문일 (YYYY-MM-DD)")
    privacy_agreed: bool = Field(..., description="개인정보 수집 동의")


# ── Response schemas ─────────────────────────────────────────────────────────


class InquiryResponse(BaseModel):
    """Inquiry submission result."""

    id: str
    type: str
    status: str
    message: str
    created_at: datetime

    model_config = {"from_attributes": True}
