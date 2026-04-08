"""
BPK Hub — HACCP Certification API Endpoints
GET    /api/haccp/institutions               — 인증기관 목록 (자체 DB)
GET    /api/haccp/institutions/{id}          — 인증기관 상세
GET    /api/haccp/regions                    — 지역 필터 옵션
GET    /api/haccp/companies                  — HACCP 인증업체 검색 (공공 API)
"""
import logging

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.schemas.haccp import HaccpInstitutionDetail, HaccpInstitutionListItem, RegionOption
from app.schemas.common import PaginatedResponse, PaginationMeta, SuccessResponse
from app.services.haccp_service import HaccpError, HaccpService
from app.services.haccp_api_service import search_haccp_companies

logger = logging.getLogger("bpk.haccp.api")

router = APIRouter(prefix="/api/haccp", tags=["HACCP"])


def _handle_haccp_error(e: HaccpError) -> None:
    """Convert HaccpError to HTTPException."""
    raise HTTPException(status_code=e.status_code, detail=e.message)


@router.get(
    "/institutions",
    response_model=PaginatedResponse[HaccpInstitutionListItem],
    summary="HACCP 인증기관 목록 조회",
    description="지역/카테고리/검색어 필터와 페이지네이션을 지원하는 인증기관 목록 API.",
)
async def list_institutions(
    page: int = Query(1, ge=1, description="페이지 번호"),
    limit: int = Query(12, ge=1, le=100, description="페이지당 항목 수"),
    region: str | None = Query(None, description="지역 필터 (정확 일치)"),
    category: str | None = Query(None, description="카테고리 필터 (정확 일치)"),
    search: str | None = Query(None, description="검색어 (기관명, 주소, 설명)"),
    db: AsyncSession = Depends(get_db),
):
    svc = HaccpService(db)
    result = await svc.list_institutions(
        page=page,
        limit=limit,
        region=region,
        category=category,
        search=search,
    )

    total = result["total"]
    total_pages = max(1, (total + limit - 1) // limit)

    return PaginatedResponse(
        data=[HaccpInstitutionListItem.model_validate(inst) for inst in result["items"]],
        meta=PaginationMeta(
            page=page,
            limit=limit,
            total=total,
            totalPages=total_pages,
            hasNext=page < total_pages,
            hasPrev=page > 1,
        ),
    )


@router.get(
    "/institutions/{institution_id}",
    response_model=SuccessResponse[HaccpInstitutionDetail],
    summary="HACCP 인증기관 상세 조회",
    description="인증기관 ID로 상세 정보를 조회합니다.",
)
async def get_institution(
    institution_id: str,
    db: AsyncSession = Depends(get_db),
):
    try:
        svc = HaccpService(db)
        institution = await svc.get_institution(institution_id)
        return SuccessResponse(data=HaccpInstitutionDetail.model_validate(institution))
    except HaccpError as e:
        _handle_haccp_error(e)


@router.get(
    "/regions",
    response_model=SuccessResponse[list[RegionOption]],
    summary="HACCP 인증기관 지역 필터 옵션",
    description="활성 인증기관이 있는 지역 목록과 각 지역의 기관 수를 반환합니다.",
)
async def get_regions(
    db: AsyncSession = Depends(get_db),
):
    svc = HaccpService(db)
    regions = await svc.get_regions()
    return SuccessResponse(data=[RegionOption(**r) for r in regions])


@router.get(
    "/companies",
    summary="HACCP 인증업체 검색 (공공 API)",
    description="공공데이터포털 HACCP 인증업체정보 API를 통해 인증업체를 검색합니다. "
                "업체명, 시도로 필터링할 수 있습니다.",
)
async def search_companies(
    company: str = Query("", description="업체명 검색어"),
    sido: str = Query("", description="시도 필터 (예: 서울, 경기)"),
    page: int = Query(1, ge=1, description="페이지 번호"),
    limit: int = Query(12, ge=1, le=100, description="페이지당 항목 수"),
):
    result = await search_haccp_companies(
        company=company,
        sido=sido,
        pageNo=page,
        numOfRows=limit,
    )

    total = result["totalCount"]
    total_pages = max(1, (total + limit - 1) // limit) if total > 0 else 1

    return {
        "success": True,
        "data": result["items"],
        "meta": {
            "page": page,
            "limit": limit,
            "total": total,
            "totalPages": total_pages,
        },
    }
