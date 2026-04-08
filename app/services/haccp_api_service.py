"""
BPK Hub — HACCP 인증업체 공공 API 연동 서비스

공공데이터포털 한국식품안전관리인증원_HACCP 인증업체정보 API를 호출하여
인증업체 목록을 검색합니다.

End Point: https://apis.data.go.kr/B553748/CertCompanyListService2/getCertCompanyListService2
제공 항목: 인증번호, 축산/식품구분, 업체명, 사업자번호, 대표자명, 주소,
         지역1(시도), 지역2(시군구), 업태코드, 업태명, 업종코드, 업종명,
         유형코드, 유형명, 인증일, 인증종료일
"""
import logging
from typing import Any

import httpx

from app.core.cache import cache_get, cache_set
from app.core.config import get_settings

logger = logging.getLogger("bpk.haccp_api")
settings = get_settings()

CACHE_TTL = 1800  # 30분


async def search_haccp_companies(
    *,
    company: str = "",
    sido: str = "",
    pageNo: int = 1,
    numOfRows: int = 12,
) -> dict[str, Any]:
    """
    HACCP 인증업체 검색.

    Parameters:
        company: 업체명 검색어
        sido: 지역(시도) 필터
        pageNo: 페이지 번호
        numOfRows: 페이지당 건수

    Returns:
        { items: [...], totalCount, pageNo, numOfRows }
    """
    if not settings.HACCP_API_KEY:
        logger.warning("HACCP_API_KEY not set — returning empty results")
        return {"items": [], "totalCount": 0, "pageNo": pageNo, "numOfRows": numOfRows}

    # 캐시 키 생성
    cache_key = f"haccp_api:company={company}:sido={sido}:p={pageNo}:n={numOfRows}"
    cached = cache_get(cache_key)
    if cached:
        logger.debug("Cache hit: %s", cache_key)
        return cached

    # API 호출 파라미터
    params: dict[str, Any] = {
        "ServiceKey": settings.HACCP_API_KEY,
        "returnType": "json",
        "pageNo": str(pageNo),
        "numOfRows": str(numOfRows),
    }
    if company:
        params["company"] = company
    if sido:
        params["sido"] = sido

    try:
        async with httpx.AsyncClient(timeout=15.0, follow_redirects=True) as client:
            resp = await client.get(settings.HACCP_API_URL, params=params)
            resp.raise_for_status()
            data = resp.json()

        result = _parse_response(data, pageNo, numOfRows)
        if result["items"]:
            cache_set(cache_key, result, CACHE_TTL)
        return result

    except httpx.HTTPStatusError as e:
        logger.error("HACCP API HTTP error: %s %s", e.response.status_code, e.response.text[:200])
    except httpx.RequestError as e:
        logger.error("HACCP API request error: %s", e)
    except Exception as e:
        logger.error("HACCP API unexpected error: %s", e, exc_info=True)

    return {"items": [], "totalCount": 0, "pageNo": pageNo, "numOfRows": numOfRows}


def _parse_response(data: dict, pageNo: int, numOfRows: int) -> dict[str, Any]:
    """공공 API JSON 응답을 파싱하여 정규화된 형태로 반환."""
    try:
        body = data.get("body", data)
        total_count = int(body.get("totalCount", 0))

        raw_items = body.get("items", [])
        if isinstance(raw_items, dict):
            # 단건일 때 dict로 오는 경우
            raw_items = [raw_items]

        items = []
        for item in raw_items:
            items.append({
                "cert_no": item.get("certno", ""),
                "food_type": item.get("food_type", ""),  # 축산/식품 구분
                "company": item.get("company", ""),
                "biz_no": item.get("bizno", ""),
                "ceo_name": item.get("ceoname", ""),
                "address": item.get("address", ""),
                "sido": item.get("sido", ""),
                "sigungu": item.get("sigungu", ""),
                "uptae_name": item.get("uptaename", ""),
                "upjong_name": item.get("upjongname", ""),
                "type_name": item.get("typename", ""),
                "cert_date": item.get("certdate", ""),
                "cert_end_date": item.get("certenddate", ""),
            })

        return {
            "items": items,
            "totalCount": total_count,
            "pageNo": pageNo,
            "numOfRows": numOfRows,
        }
    except Exception as e:
        logger.error("Failed to parse HACCP API response: %s", e)
        return {"items": [], "totalCount": 0, "pageNo": pageNo, "numOfRows": numOfRows}
