"""
BPK Hub — Market Price Schemas
Pydantic models for the /api/market endpoints.
"""
from pydantic import BaseModel, Field
from typing import Any


class PriceItem(BaseModel):
    """Single commodity price data."""
    commodity: str = Field(description="원자재 코드 (e.g. WHEAT_FLOUR)")
    label: str = Field(description="한글 표시명 (e.g. 밀가루)")
    unit: str = Field(description="단위 (e.g. kg, L)")
    price: float | None = Field(description="현재가 (원)")
    prev_price: float | None = Field(None, description="전일가 (원)")
    week_price: float | None = Field(None, description="1주일전 가격")
    month_price: float | None = Field(None, description="1개월전 가격")
    year_price: float | None = Field(None, description="1년전 가격")
    change_amount: float | None = Field(None, description="등락폭 (원)")
    change_rate: float | None = Field(None, description="등락률 (%)")
    direction: str = Field("stable", description="등락 방향: up / down / stable")
    comparison_basis: str | None = Field(None, description="비교 기준: 전일 대비 / 주간 대비")
    date: str = Field(description="기준 일자")
    stale: bool = Field(False, description="캐시/폴백 데이터 여부")


class PricesResponse(BaseModel):
    """GET /api/market/prices response."""
    success: bool = True
    data: list[PriceItem]
    count: int = Field(description="반환된 항목 수")


class TrendPoint(BaseModel):
    """Single data point in a trend series."""
    date: str
    price: float


class TrendData(BaseModel):
    """Price trend data for a single commodity."""
    commodity: str
    label: str
    unit: str
    period: str = Field(description="기간: daily / weekly / monthly")
    data: list[TrendPoint]
    stale: bool = False


class TrendResponse(BaseModel):
    """GET /api/market/trends response."""
    success: bool = True
    data: TrendData
