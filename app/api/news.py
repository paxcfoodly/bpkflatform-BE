"""
BPK Hub — News API Endpoints
GET    /api/news               — 뉴스 목록 (페이지네이션, 필터)
GET    /api/news/{id}          — 뉴스 상세
POST   /api/admin/news         — 뉴스 등록 (admin)
PUT    /api/admin/news/{id}    — 뉴스 수정 (admin)
DELETE /api/admin/news/{id}    — 뉴스 삭제 (admin)
"""
import logging
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.middleware.auth import require_admin
from app.schemas.common import PaginatedResponse, PaginationMeta, SuccessResponse
from app.schemas.news import (
    NewsCreateRequest,
    NewsDetailResponse,
    NewsListItem,
    NewsUpdateRequest,
)
from app.services.news_service import NewsError, NewsService

logger = logging.getLogger("bpk.news.api")


# ── Public router (/api/news) ────────────────────────────────────────────────
router = APIRouter(prefix="/api/news", tags=["News"])


def _handle_news_error(e: NewsError) -> None:
    """Convert NewsError to HTTPException."""
    raise HTTPException(status_code=e.status_code, detail=e.message)


@router.get(
    "",
    response_model=PaginatedResponse[NewsListItem],
    summary="뉴스 목록 조회",
    description="페이지네이션, 유형 필터, 검색을 지원하는 뉴스 목록 API. 발행된 뉴스만 표시.",
)
async def list_news(
    page: int = Query(1, ge=1, description="페이지 번호"),
    limit: int = Query(12, ge=1, le=100, description="페이지당 항목 수"),
    type: str | None = Query(None, description="뉴스 유형 필터 (NEWS, NOTICE)"),
    search: str | None = Query(None, description="검색어 (제목, 내용, 요약)"),
    db: AsyncSession = Depends(get_db),
):
    svc = NewsService(db)
    result = await svc.list_news(
        page=page,
        limit=limit,
        type_filter=type,
        published_only=True,
        search=search,
    )

    total = result["total"]
    total_pages = max(1, (total + limit - 1) // limit)

    return PaginatedResponse(
        data=[NewsListItem(**item) for item in result["items"]],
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
    "/{news_id}",
    response_model=SuccessResponse[NewsDetailResponse],
    summary="뉴스 상세 조회",
    description="뉴스 ID로 상세 정보를 조회합니다. 조회 시 조회수가 1 증가합니다.",
)
async def get_news(news_id: str, db: AsyncSession = Depends(get_db)):
    try:
        svc = NewsService(db)
        detail = await svc.get_news(news_id)
        return SuccessResponse(data=NewsDetailResponse(**detail))
    except NewsError as e:
        _handle_news_error(e)


# ── Admin router (/api/admin/news) ───────────────────────────────────────────
admin_router = APIRouter(prefix="/api/admin/news", tags=["Admin - News"])


@admin_router.get(
    "",
    response_model=PaginatedResponse[NewsListItem],
    summary="뉴스 목록 조회 (관리자)",
    description="관리자용 뉴스 목록. 미발행 포함 전체 목록 조회.",
)
async def admin_list_news(
    admin: Annotated[dict, Depends(require_admin)],
    page: int = Query(1, ge=1, description="페이지 번호"),
    limit: int = Query(20, ge=1, le=100, description="페이지당 항목 수"),
    type: str | None = Query(None, description="뉴스 유형 필터 (NEWS, NOTICE)"),
    search: str | None = Query(None, description="검색어 (제목, 내용, 요약)"),
    db: AsyncSession = Depends(get_db),
):
    svc = NewsService(db)
    result = await svc.list_news(
        page=page,
        limit=limit,
        type_filter=type,
        published_only=False,
        search=search,
    )

    total = result["total"]
    total_pages = max(1, (total + limit - 1) // limit)

    return PaginatedResponse(
        data=[NewsListItem(**item) for item in result["items"]],
        meta=PaginationMeta(
            page=page,
            limit=limit,
            total=total,
            totalPages=total_pages,
            hasNext=page < total_pages,
            hasPrev=page > 1,
        ),
    )


@admin_router.post(
    "",
    response_model=SuccessResponse[NewsDetailResponse],
    status_code=201,
    summary="뉴스 등록 (관리자)",
    description="관리자만 접근 가능. 새 뉴스/공지를 등록합니다.",
)
async def create_news(
    req: NewsCreateRequest,
    admin: Annotated[dict, Depends(require_admin)],
    db: AsyncSession = Depends(get_db),
):
    try:
        svc = NewsService(db)
        detail = await svc.create_news(req.model_dump(), author_id=admin["id"])
        return SuccessResponse(data=NewsDetailResponse(**detail))
    except NewsError as e:
        _handle_news_error(e)


@admin_router.put(
    "/{news_id}",
    response_model=SuccessResponse[NewsDetailResponse],
    summary="뉴스 수정 (관리자)",
    description="관리자만 접근 가능. 기존 뉴스/공지 정보를 수정합니다.",
)
async def update_news(
    news_id: str,
    req: NewsUpdateRequest,
    admin: Annotated[dict, Depends(require_admin)],
    db: AsyncSession = Depends(get_db),
):
    try:
        svc = NewsService(db)
        detail = await svc.update_news(news_id, req.model_dump(exclude_unset=True))
        return SuccessResponse(data=NewsDetailResponse(**detail))
    except NewsError as e:
        _handle_news_error(e)


@admin_router.delete(
    "/{news_id}",
    status_code=200,
    summary="뉴스 삭제 (관리자)",
    description="관리자만 접근 가능. 뉴스/공지를 삭제합니다.",
)
async def delete_news(
    news_id: str,
    admin: Annotated[dict, Depends(require_admin)],
    db: AsyncSession = Depends(get_db),
):
    try:
        svc = NewsService(db)
        await svc.delete_news(news_id)
        return SuccessResponse(data={"message": "뉴스가 삭제되었습니다."})
    except NewsError as e:
        _handle_news_error(e)
