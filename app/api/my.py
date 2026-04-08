"""
BPK Hub — 마이페이지 API Endpoints
GET    /api/my/summary                — 마이페이지 요약
GET    /api/my/scraps                 — 스크랩 목록
DELETE /api/my/scraps/{id}            — 스크랩 삭제
GET    /api/my/inquiries              — 내 문의 목록
GET    /api/my/inquiries/{id}         — 내 문의 상세
GET    /api/my/posts                  — 내 게시글 목록
GET    /api/my/profile                — 내 프로필 조회
PUT    /api/my/profile                — 프로필 수정
PUT    /api/my/password               — 비밀번호 변경
DELETE /api/my/account                — 회원 탈퇴
GET    /api/my/notification-settings  — 알림 설정 조회
PUT    /api/my/notification-settings  — 알림 설정 변경
"""
import logging
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.limiter import limiter
from app.middleware.auth import get_current_user
from app.schemas.common import PaginatedResponse, PaginationMeta, SuccessResponse
from app.schemas.my import (
    AccountDeleteRequest,
    MyInquiryDetail,
    MyInquiryListItem,
    MyPageSummary,
    MyPostListItem,
    NotificationSettingsResponse,
    NotificationSettingsUpdateRequest,
    PasswordChangeRequest,
    ProfileResponse,
    ProfileUpdateRequest,
    ScrapListItem,
)
from app.services.my_service import MyService, MyServiceError

logger = logging.getLogger("bpk.my.api")

router = APIRouter(prefix="/api/my", tags=["MyPage"])

_svc = MyService()


def _handle_error(e: MyServiceError) -> None:
    """Convert MyServiceError to HTTPException."""
    raise HTTPException(status_code=e.status_code, detail=e.message)


# ── Summary ──────────────────────────────────────────────────────────────────

@router.get(
    "/summary",
    response_model=SuccessResponse[MyPageSummary],
    summary="마이페이지 요약",
)
async def get_summary(
    user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    logger.info("마이페이지 요약 조회: user=%s", user["id"])
    try:
        data = await _svc.get_summary(db, user_id=user["id"])
        return SuccessResponse(data=MyPageSummary(**data))
    except MyServiceError as e:
        _handle_error(e)


# ── Scraps ───────────────────────────────────────────────────────────────────

@router.get(
    "/scraps",
    response_model=PaginatedResponse[ScrapListItem],
    summary="스크랩 목록 조회",
)
async def list_scraps(
    target_type: str | None = Query(None, description="스크랩 유형 (ANNOUNCEMENT, PRODUCT, POST)"),
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    logger.info("스크랩 목록 조회: user=%s, type=%s", user["id"], target_type)
    try:
        result = await _svc.get_scraps(
            db, user_id=user["id"], target_type=target_type, page=page, limit=limit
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
    except MyServiceError as e:
        _handle_error(e)


@router.delete(
    "/scraps/{scrap_id}",
    response_model=SuccessResponse[dict],
    summary="스크랩 삭제",
)
async def delete_scrap(
    scrap_id: str,
    user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    logger.info("스크랩 삭제: user=%s, scrap=%s", user["id"], scrap_id)
    try:
        await _svc.delete_scrap(db, user_id=user["id"], scrap_id=scrap_id)
        return SuccessResponse(data={"deleted": True})
    except MyServiceError as e:
        _handle_error(e)


# ── Inquiries ────────────────────────────────────────────────────────────────

@router.get(
    "/inquiries",
    response_model=PaginatedResponse[MyInquiryListItem],
    summary="내 문의 목록 조회",
)
async def list_inquiries(
    type: str | None = Query(None, description="문의 유형 (QUOTE, CONTACT, AS)"),
    status: str | None = Query(None, description="문의 상태"),
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    logger.info("내 문의 목록 조회: user=%s", user["id"])
    try:
        result = await _svc.get_inquiries(
            db, user_id=user["id"], inquiry_type=type, status=status, page=page, limit=limit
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
    except MyServiceError as e:
        _handle_error(e)


@router.get(
    "/inquiries/{inquiry_id}",
    response_model=SuccessResponse[MyInquiryDetail],
    summary="내 문의 상세 조회",
)
async def get_inquiry(
    inquiry_id: str,
    user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    logger.info("내 문의 상세 조회: user=%s, inquiry=%s", user["id"], inquiry_id)
    try:
        inquiry = await _svc.get_inquiry(db, user_id=user["id"], inquiry_id=inquiry_id)
        return SuccessResponse(data=MyInquiryDetail.model_validate(inquiry))
    except MyServiceError as e:
        _handle_error(e)


# ── Posts ─────────────────────────────────────────────────────────────────────

@router.get(
    "/posts",
    response_model=PaginatedResponse[MyPostListItem],
    summary="내 게시글 목록 조회",
)
async def list_posts(
    board_type: str | None = Query(None, description="게시판 유형 (FREE, QUESTION, INFO, JOB)"),
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    logger.info("내 게시글 목록 조회: user=%s", user["id"])
    try:
        result = await _svc.get_posts(
            db, user_id=user["id"], board_type=board_type, page=page, limit=limit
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
    except MyServiceError as e:
        _handle_error(e)


# ── Profile ──────────────────────────────────────────────────────────────────

@router.get(
    "/profile",
    response_model=SuccessResponse[ProfileResponse],
    summary="내 프로필 조회",
)
async def get_profile(
    user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    logger.info("프로필 조회: user=%s", user["id"])
    try:
        profile = await _svc.get_profile(db, user_id=user["id"])
        return SuccessResponse(data=ProfileResponse.model_validate(profile))
    except MyServiceError as e:
        _handle_error(e)


@router.put(
    "/profile",
    response_model=SuccessResponse[ProfileResponse],
    summary="프로필 수정",
)
async def update_profile(
    body: ProfileUpdateRequest,
    user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    logger.info("프로필 수정: user=%s", user["id"])
    try:
        updated = await _svc.update_profile(
            db, user_id=user["id"], data=body.model_dump(exclude_unset=True)
        )
        return SuccessResponse(data=ProfileResponse.model_validate(updated))
    except MyServiceError as e:
        _handle_error(e)


# ── Password ─────────────────────────────────────────────────────────────────

@router.put(
    "/password",
    response_model=SuccessResponse[dict],
    summary="비밀번호 변경",
)
@limiter.limit("5/minute")
async def change_password(
    request: Request,
    body: PasswordChangeRequest,
    user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    logger.info("비밀번호 변경 요청: user=%s", user["id"])
    try:
        await _svc.change_password(
            db,
            user_id=user["id"],
            current_password=body.current_password,
            new_password=body.new_password,
        )
        return SuccessResponse(data={"changed": True})
    except MyServiceError as e:
        _handle_error(e)


# ── Account Deletion ─────────────────────────────────────────────────────────

@router.delete(
    "/account",
    response_model=SuccessResponse[dict],
    summary="회원 탈퇴",
)
@limiter.limit("3/minute")
async def delete_account(
    request: Request,
    body: AccountDeleteRequest,
    user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    logger.info("회원 탈퇴 요청: user=%s", user["id"])
    try:
        await _svc.delete_account(
            db,
            user_id=user["id"],
            password=body.password,
            reason=body.reason,
        )
        return SuccessResponse(data={"deleted": True})
    except MyServiceError as e:
        _handle_error(e)


# ── Notification Settings ────────────────────────────────────────────────────

@router.get(
    "/notification-settings",
    response_model=SuccessResponse[NotificationSettingsResponse],
    summary="알림 설정 조회",
)
async def get_notification_settings(
    user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    logger.info("알림 설정 조회: user=%s", user["id"])
    try:
        setting = await _svc.get_notification_settings(db, user_id=user["id"])
        return SuccessResponse(data=NotificationSettingsResponse.model_validate(setting))
    except MyServiceError as e:
        _handle_error(e)


@router.put(
    "/notification-settings",
    response_model=SuccessResponse[NotificationSettingsResponse],
    summary="알림 설정 변경",
)
async def update_notification_settings(
    body: NotificationSettingsUpdateRequest,
    user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    logger.info("알림 설정 변경: user=%s", user["id"])
    try:
        setting = await _svc.update_notification_settings(
            db, user_id=user["id"], data=body.model_dump(exclude_unset=True)
        )
        return SuccessResponse(data=NotificationSettingsResponse.model_validate(setting))
    except MyServiceError as e:
        _handle_error(e)
