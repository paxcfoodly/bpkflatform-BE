"""
BPK Hub — Market Price API Endpoints
GET  /api/market/prices          — 8종 원자재 현재가 + 등락폭 + 등락률
GET  /api/market/trends          — 원자재별 일간/주간/월간 추이 데이터
"""
import logging

from fastapi import APIRouter, HTTPException, Query

from app.schemas.market import (
    PriceItem,
    PricesResponse,
    TrendData,
    TrendPoint,
    TrendResponse,
)
from app.services.kamis_service import (
    KAMIS_ITEM_MAP,
    get_current_prices,
    get_price_trends,
)

logger = logging.getLogger("bpk.market.api")

router = APIRouter(prefix="/api/market", tags=["Market Prices"])


@router.get(
    "/prices",
    response_model=PricesResponse,
    summary="원자재 시세 목록",
    description="8종 원자재(밀가루, 설탕, 식용유, 쌀, 우유, 달걀, 돼지고기, 닭고기)의 "
                "현재가·전일가·등락폭·등락률을 반환합니다. "
                "KAMIS API → 메모리 캐시(5분) → 마지막 성공 데이터 fallback 순으로 조회합니다.",
)
async def get_prices():
    """Return current prices for all 8 tracked commodities."""
    try:
        prices = await get_current_prices()
        items = [PriceItem(**p) for p in prices]
        return PricesResponse(data=items, count=len(items))
    except Exception as e:
        logger.error("Failed to get market prices: %s", e, exc_info=True)
        raise HTTPException(
            status_code=503,
            detail="시세 정보를 불러올 수 없습니다. 잠시 후 다시 시도해주세요.",
        )


@router.get(
    "/trends",
    response_model=TrendResponse,
    summary="원자재 가격 추이",
    description="특정 원자재의 일간(30일)/주간(3개월)/월간(12개월) 가격 추이를 반환합니다.",
)
async def get_trends(
    item: str = Query(
        ...,
        description="원자재 코드 (WHEAT_FLOUR, SUGAR, SOYBEAN_OIL, RICE, MILK, EGG, PORK, CHICKEN)",
    ),
    period: str = Query(
        "monthly",
        description="조회 기간 (daily, weekly, monthly)",
    ),
):
    """Return price trends for a specific commodity."""
    item_upper = item.upper()

    # Validate commodity
    if item_upper not in KAMIS_ITEM_MAP:
        valid_items = ", ".join(KAMIS_ITEM_MAP.keys())
        raise HTTPException(
            status_code=400,
            detail=f"지원하지 않는 원자재입니다. 사용 가능: {valid_items}",
        )

    # Validate period
    valid_periods = ("daily", "weekly", "monthly")
    if period not in valid_periods:
        raise HTTPException(
            status_code=400,
            detail=f"지원하지 않는 기간입니다. 사용 가능: {', '.join(valid_periods)}",
        )

    try:
        result = await get_price_trends(item_upper, period)

        if "error" in result:
            raise HTTPException(status_code=400, detail=result["error"])

        trend = TrendData(
            commodity=result["commodity"],
            label=result["label"],
            unit=result["unit"],
            period=result["period"],
            data=[TrendPoint(**pt) for pt in result.get("data", [])],
            stale=result.get("stale", False),
        )
        return TrendResponse(data=trend)

    except HTTPException:
        raise
    except Exception as e:
        logger.error("Failed to get trends for %s/%s: %s", item, period, e, exc_info=True)
        raise HTTPException(
            status_code=503,
            detail="가격 추이 정보를 불러올 수 없습니다. 잠시 후 다시 시도해주세요.",
        )
