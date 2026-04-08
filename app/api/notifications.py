"""
BPK Hub — 알림 API Endpoints
GET  /api/notifications              — 알림 목록
PUT  /api/notifications/{id}/read    — 알림 읽음
PUT  /api/notifications/read-all     — 전체 읽음
GET  /api/notifications/unread-count — 안 읽은 알림 수
"""
import logging
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.middleware.auth import get_current_user
from app.schemas.common import PaginatedResponse, PaginationMeta, SuccessResponse
from app.schemas.notification import (
    NotificationListItem,
    NotificationReadResponse,
    UnreadCountResponse,
)
from app.services.notification_service import (
    NotificationService,
    NotificationServiceError,
)

logger = logging.getLogger("bpk.notification.api")

router = APIRouter(prefix="/api/notifications", tags=["Notifications"])

_svc = NotificationService()


def _handle_error(e: NotificationServiceError) -> None:
    """Convert NotificationServiceError to HTTPException."""
    raise HTTPException(status_code=e.status_code, detail=e.message)


# ── List ─────────────────────────────────────────────────────────────────────

@router.get(
    "",
    response_model=PaginatedResponse[NotificationListItem],
    summary="알림 목록 조회",
)
async def list_notifications(
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    logger.info("알림 목록 조회: user=%s", user["id"])
    try:
        result = await _svc.list_notifications(
            db, user_id=user["id"], page=page, limit=limit
        )
        total = result["total"]
        total_pages = max(1, (total + limit - 1) // limit)
        return PaginatedResponse(
            data=result["items"],
            meta=PaginationMeta(
                page=page,
                limit=limit,
                total=total,
                totalPages=total_pages,
                hasNext=page < total_pages,
                hasPrev=page > 1,
            ),
        )
    except NotificationServiceError as e:
        _handle_error(e)


# ── Mark read ────────────────────────────────────────────────────────────────

@router.put(
    "/{notification_id}/read",
    response_model=SuccessResponse[NotificationReadResponse],
    summary="알림 읽음 처리",
)
async def mark_read(
    notification_id: str,
    user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    logger.info("알림 읽음: user=%s, notification=%s", user["id"], notification_id)
    try:
        data = await _svc.mark_read(
            db, user_id=user["id"], notification_id=notification_id
        )
        return SuccessResponse(data=NotificationReadResponse(**data))
    except NotificationServiceError as e:
        _handle_error(e)


# ── Mark all read ────────────────────────────────────────────────────────────

@router.put(
    "/read-all",
    response_model=SuccessResponse[dict],
    summary="전체 알림 읽음 처리",
)
async def mark_all_read(
    user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    logger.info("알림 전체 읽음: user=%s", user["id"])
    try:
        count = await _svc.mark_all_read(db, user_id=user["id"])
        return SuccessResponse(data={"marked_count": count})
    except NotificationServiceError as e:
        _handle_error(e)


# ── Unread count ─────────────────────────────────────────────────────────────

@router.get(
    "/unread-count",
    response_model=SuccessResponse[UnreadCountResponse],
    summary="안 읽은 알림 수",
)
async def get_unread_count(
    user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    logger.info("안 읽은 알림 수 조회: user=%s", user["id"])
    try:
        count = await _svc.get_unread_count(db, user_id=user["id"])
        return SuccessResponse(data=UnreadCountResponse(unread_count=count))
    except NotificationServiceError as e:
        _handle_error(e)
