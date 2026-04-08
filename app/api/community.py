"""
BPK Hub — Community API Endpoints
GET    /api/community/posts              — 게시글 목록
GET    /api/community/posts/{id}         — 게시글 상세
POST   /api/community/posts              — 글 작성 (JWT)
PUT    /api/community/posts/{id}         — 글 수정 (JWT)
DELETE /api/community/posts/{id}         — 글 삭제 (JWT)
POST   /api/community/posts/{id}/like    — 좋아요 토글 (JWT)
POST   /api/community/posts/{id}/scrap   — 스크랩 토글 (JWT)
GET    /api/community/posts/{id}/comments — 댓글 목록
POST   /api/community/posts/{id}/comments — 댓글 작성 (JWT)
PUT    /api/community/comments/{id}       — 댓글 수정 (JWT)
DELETE /api/community/comments/{id}       — 댓글 삭제 (JWT)
"""
import logging
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.limiter import limiter
from app.middleware.auth import get_current_user, get_current_user_optional
from app.schemas.common import PaginatedResponse, PaginationMeta, SuccessResponse
from app.schemas.community import (
    CommentCreate,
    CommentResponse,
    CommentUpdate,
    LikeResponse,
    PostCreate,
    PostDetail,
    PostListItem,
    PostUpdate,
    ScrapResponse,
)
from app.services.community_service import CommunityError, CommunityService

logger = logging.getLogger("bpk.community.api")

router = APIRouter(prefix="/api/community", tags=["Community"])

_svc = CommunityService()


def _handle_error(e: CommunityError) -> None:
    """Convert CommunityError to HTTPException."""
    raise HTTPException(status_code=e.status_code, detail=e.message)


# ── Posts ────────────────────────────────────────────────────────────────────

@router.get(
    "/posts",
    response_model=PaginatedResponse[PostListItem],
    summary="게시글 목록 조회",
)
async def list_posts(
    board_type: str | None = Query(None, description="게시판 유형 (FREE, QUESTION, INFO, JOB)"),
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    search: str | None = Query(None, description="검색어 (제목, 내용)"),
    sort_by: str = Query("created_at", description="정렬 기준"),
    sort_order: str = Query("desc", description="정렬 방향"),
    user: dict | None = Depends(get_current_user_optional),
    db: AsyncSession = Depends(get_db),
):
    try:
        result = await _svc.list_posts(
            db,
            board_type=board_type,
            page=page,
            limit=limit,
            search=search,
            sort_by=sort_by,
            sort_order=sort_order,
            user_id=user["id"] if user else None,
        )
        total = result["total"]
        total_pages = max(1, (total + limit - 1) // limit)
        return PaginatedResponse(
            data=[PostListItem(**item) for item in result["items"]],
            meta=PaginationMeta(
                page=page,
                limit=limit,
                total=total,
                totalPages=total_pages,
                hasNext=page < total_pages,
                hasPrev=page > 1,
            ),
        )
    except CommunityError as e:
        _handle_error(e)


@router.get(
    "/posts/{post_id}",
    response_model=SuccessResponse[PostDetail],
    summary="게시글 상세 조회",
)
async def get_post(
    post_id: str,
    user: dict | None = Depends(get_current_user_optional),
    db: AsyncSession = Depends(get_db),
):
    try:
        detail = await _svc.get_post(db, post_id, user_id=user["id"] if user else None)
        return SuccessResponse(data=PostDetail(**detail))
    except CommunityError as e:
        _handle_error(e)


@router.post(
    "/posts",
    response_model=SuccessResponse[PostDetail],
    status_code=201,
    summary="게시글 작성",
)
@limiter.limit("3/minute")
async def create_post(
    request: Request,
    body: PostCreate,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: AsyncSession = Depends(get_db),
):
    try:
        detail = await _svc.create_post(db, current_user["id"], body)
        return SuccessResponse(data=PostDetail(**detail))
    except CommunityError as e:
        _handle_error(e)


@router.put(
    "/posts/{post_id}",
    response_model=SuccessResponse[PostDetail],
    summary="게시글 수정",
)
async def update_post(
    post_id: str,
    body: PostUpdate,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: AsyncSession = Depends(get_db),
):
    try:
        detail = await _svc.update_post(db, current_user["id"], post_id, body)
        return SuccessResponse(data=PostDetail(**detail))
    except CommunityError as e:
        _handle_error(e)


@router.delete(
    "/posts/{post_id}",
    summary="게시글 삭제",
)
async def delete_post(
    post_id: str,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: AsyncSession = Depends(get_db),
):
    try:
        await _svc.delete_post(db, current_user["id"], post_id)
        return {"success": True, "message": "게시글이 삭제되었습니다."}
    except CommunityError as e:
        _handle_error(e)


@router.post(
    "/posts/{post_id}/like",
    response_model=SuccessResponse[LikeResponse],
    summary="좋아요 토글",
)
async def toggle_like(
    post_id: str,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: AsyncSession = Depends(get_db),
):
    try:
        result = await _svc.toggle_like(db, current_user["id"], post_id)
        return SuccessResponse(data=LikeResponse(**result))
    except CommunityError as e:
        _handle_error(e)


@router.post(
    "/posts/{post_id}/scrap",
    response_model=SuccessResponse[ScrapResponse],
    summary="스크랩 토글",
)
async def toggle_scrap(
    post_id: str,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: AsyncSession = Depends(get_db),
):
    try:
        result = await _svc.toggle_scrap(db, current_user["id"], post_id)
        return SuccessResponse(data=ScrapResponse(**result))
    except CommunityError as e:
        _handle_error(e)


# ── Comments ─────────────────────────────────────────────────────────────────

@router.get(
    "/posts/{post_id}/comments",
    response_model=SuccessResponse[list[CommentResponse]],
    summary="댓글 목록 조회",
)
async def list_comments(
    post_id: str,
    db: AsyncSession = Depends(get_db),
):
    try:
        comments = await _svc.list_comments(db, post_id)
        return SuccessResponse(data=[CommentResponse(**c) for c in comments])
    except CommunityError as e:
        _handle_error(e)


@router.post(
    "/posts/{post_id}/comments",
    response_model=SuccessResponse[CommentResponse],
    status_code=201,
    summary="댓글 작성",
)
@limiter.limit("5/minute")
async def create_comment(
    request: Request,
    post_id: str,
    body: CommentCreate,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: AsyncSession = Depends(get_db),
):
    try:
        comment = await _svc.create_comment(db, current_user["id"], post_id, body)
        return SuccessResponse(data=CommentResponse(**comment))
    except CommunityError as e:
        _handle_error(e)


@router.put(
    "/comments/{comment_id}",
    response_model=SuccessResponse[CommentResponse],
    summary="댓글 수정",
)
async def update_comment(
    comment_id: str,
    body: CommentUpdate,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: AsyncSession = Depends(get_db),
):
    try:
        comment = await _svc.update_comment(db, current_user["id"], comment_id, body)
        return SuccessResponse(data=CommentResponse(**comment))
    except CommunityError as e:
        _handle_error(e)


@router.delete(
    "/comments/{comment_id}",
    summary="댓글 삭제",
)
async def delete_comment(
    comment_id: str,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: AsyncSession = Depends(get_db),
):
    try:
        await _svc.delete_comment(db, current_user["id"], comment_id)
        return {"success": True, "message": "댓글이 삭제되었습니다."}
    except CommunityError as e:
        _handle_error(e)
