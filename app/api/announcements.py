"""
BPK Hub — Announcement API Endpoints
GET    /api/announcements               — 공고 목록 (필터, 페이지네이션, D-Day)
GET    /api/announcements/{id}          — 공고 상세
POST   /api/announcements/{id}/scrap    — 스크랩 추가/제거 (JWT 필수)
POST   /api/admin/announcements         — 공고 등록 (admin)
PUT    /api/admin/announcements/{id}    — 공고 수정 (admin)
DELETE /api/admin/announcements/{id}    — 공고 삭제 (admin)
POST   /api/admin/announcements/collect — 수동 수집 트리거 (admin)
"""
import logging
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.middleware.auth import get_current_user, get_current_user_optional, require_admin
from app.schemas.announcement import (
    AnnouncementCreateRequest,
    AnnouncementDetail,
    AnnouncementListItem,
    AnnouncementUpdateRequest,
    CollectionStatsResponse,
    ScrapResponse,
)
from app.schemas.common import PaginatedResponse, PaginationMeta, SuccessResponse
from app.services.announcement_service import AnnouncementError, AnnouncementService
from app.services.announcement_crawler import run_collection

logger = logging.getLogger("bpk.announcement.api")


# ── Public router (/api/announcements) ───────────────────────────────────────
router = APIRouter(prefix="/api/announcements", tags=["Announcements"])


def _handle_announcement_error(e: AnnouncementError) -> None:
    """Convert AnnouncementError to HTTPException."""
    raise HTTPException(status_code=e.status_code, detail=e.message)


@router.get(
    "",
    response_model=PaginatedResponse[AnnouncementListItem],
    summary="공고 목록 조회",
    description="페이지네이션, 부처/지원유형 필터, 마감일순 정렬, D-Day 뱃지를 지원하는 공고 목록 API.",
)
async def list_announcements(
    page: int = Query(1, ge=1, description="페이지 번호"),
    limit: int = Query(12, ge=1, le=100, description="페이지당 항목 수"),
    organization: str | None = Query(None, description="기관명 필터 (부분 일치)"),
    category: str | None = Query(None, description="분야 필터 (금융, 기술, 인력 등)"),
    status: str | None = Query(None, description="상태 필터 (OPEN, CLOSED, UPCOMING)"),
    search: str | None = Query(None, description="검색어 (제목, 내용, 기관명)"),
    sort_by: str = Query("end_date", description="정렬 기준 (end_date, created_at, view_count)"),
    sort_order: str = Query("asc", description="정렬 방향 (asc=마감 임박순, desc)"),
    user: dict | None = Depends(get_current_user_optional),
    db: AsyncSession = Depends(get_db),
):
    # Validate sort parameters
    allowed_sort = {"end_date", "created_at", "collected_at", "title", "view_count"}
    if sort_by not in allowed_sort:
        raise HTTPException(
            status_code=400,
            detail=f"sort_by는 {allowed_sort} 중 하나여야 합니다.",
        )
    if sort_order not in ("asc", "desc"):
        raise HTTPException(status_code=400, detail="sort_order는 asc 또는 desc여야 합니다.")

    svc = AnnouncementService(db)
    result = await svc.list_announcements(
        page=page,
        limit=limit,
        organization=organization,
        category=category,
        status=status,
        search=search,
        sort_by=sort_by,
        sort_order=sort_order,
        user_id=user["id"] if user else None,
    )

    total = result["total"]
    total_pages = max(1, (total + limit - 1) // limit)

    return PaginatedResponse(
        data=[AnnouncementListItem(**item) for item in result["items"]],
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
    "/{announcement_id}",
    response_model=SuccessResponse[AnnouncementDetail],
    summary="공고 상세 조회",
    description="공고 ID로 상세 정보를 조회합니다. 조회 시 조회수가 1 증가합니다.",
)
async def get_announcement(
    announcement_id: str,
    user: dict | None = Depends(get_current_user_optional),
    db: AsyncSession = Depends(get_db),
):
    try:
        svc = AnnouncementService(db)
        detail = await svc.get_announcement(
            announcement_id,
            user_id=user["id"] if user else None,
        )
        return SuccessResponse(data=AnnouncementDetail(**detail))
    except AnnouncementError as e:
        _handle_announcement_error(e)


@router.post(
    "/{announcement_id}/scrap",
    response_model=SuccessResponse[ScrapResponse],
    summary="공고 스크랩 추가/제거",
    description="JWT 필수. 스크랩되어 있으면 해제, 아니면 추가합니다.",
)
async def toggle_scrap(
    announcement_id: str,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: AsyncSession = Depends(get_db),
):
    try:
        svc = AnnouncementService(db)
        result = await svc.toggle_scrap(announcement_id, current_user["id"])
        return SuccessResponse(data=ScrapResponse(**result))
    except AnnouncementError as e:
        _handle_announcement_error(e)


# ── Admin router (/api/admin/announcements) ──────────────────────────────────
admin_router = APIRouter(prefix="/api/admin/announcements", tags=["Admin - Announcements"])


@admin_router.post(
    "",
    response_model=SuccessResponse[AnnouncementDetail],
    status_code=201,
    summary="공고 등록 (관리자)",
    description="관리자만 접근 가능. 공고를 수동으로 등록합니다.",
)
async def create_announcement(
    req: AnnouncementCreateRequest,
    admin: Annotated[dict, Depends(require_admin)],
    db: AsyncSession = Depends(get_db),
):
    try:
        svc = AnnouncementService(db)
        detail = await svc.create_announcement(req.model_dump())
        return SuccessResponse(data=AnnouncementDetail(**detail))
    except AnnouncementError as e:
        _handle_announcement_error(e)


@admin_router.put(
    "/{announcement_id}",
    response_model=SuccessResponse[AnnouncementDetail],
    summary="공고 수정 (관리자)",
    description="관리자만 접근 가능. 기존 공고 정보를 수정합니다.",
)
async def update_announcement(
    announcement_id: str,
    req: AnnouncementUpdateRequest,
    admin: Annotated[dict, Depends(require_admin)],
    db: AsyncSession = Depends(get_db),
):
    try:
        svc = AnnouncementService(db)
        detail = await svc.update_announcement(
            announcement_id, req.model_dump(exclude_unset=True)
        )
        return SuccessResponse(data=AnnouncementDetail(**detail))
    except AnnouncementError as e:
        _handle_announcement_error(e)


@admin_router.delete(
    "/{announcement_id}",
    status_code=200,
    summary="공고 삭제 (관리자)",
    description="관리자만 접근 가능. 공고를 삭제합니다.",
)
async def delete_announcement(
    announcement_id: str,
    admin: Annotated[dict, Depends(require_admin)],
    db: AsyncSession = Depends(get_db),
):
    try:
        svc = AnnouncementService(db)
        await svc.delete_announcement(announcement_id)
        return SuccessResponse(data={"message": "공고가 삭제되었습니다."})
    except AnnouncementError as e:
        _handle_announcement_error(e)


@admin_router.post(
    "/collect",
    response_model=SuccessResponse[CollectionStatsResponse],
    summary="공고 수동 수집 (관리자)",
    description="관리자만 접근 가능. 기업마당 API에서 공고를 즉시 수집합니다.",
)
async def trigger_collection(
    admin: Annotated[dict, Depends(require_admin)],
    max_pages: int = Query(3, ge=1, le=10, description="최대 페이지 수"),
    page_size: int = Query(50, ge=10, le=100, description="페이지당 항목 수"),
):
    logger.info("Admin %s triggered manual announcement collection", admin["id"])
    stats = await run_collection(max_pages=max_pages, page_size=page_size)
    return SuccessResponse(data=CollectionStatsResponse(**stats))
