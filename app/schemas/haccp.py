"""
BPK Hub — HACCP Certification Institution Schemas
"""
from datetime import datetime

from pydantic import BaseModel


class HaccpInstitutionListItem(BaseModel):
    """HACCP 인증기관 목록 아이템."""
    id: str
    name: str
    address: str | None = None
    phone: str | None = None
    email: str | None = None
    website: str | None = None
    region: str | None = None
    category: str | None = None
    is_active: bool = True

    model_config = {"from_attributes": True}


class HaccpInstitutionDetail(BaseModel):
    """HACCP 인증기관 상세 정보."""
    id: str
    name: str
    address: str | None = None
    phone: str | None = None
    fax: str | None = None
    email: str | None = None
    website: str | None = None
    region: str | None = None
    category: str | None = None
    description: str | None = None
    is_active: bool = True
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class RegionOption(BaseModel):
    """지역 필터 옵션 (지역명 + 기관 수)."""
    region: str
    count: int
