"""
BPK Hub — Admin Community Management API.
GET /api/admin/community — 게시글 목록 (검색, 필터, 페이지네이션)
PATCH /api/admin/community/:id/status — 게시글 상태 변경 (ACTIVE, HIDDEN, DELETED)
PATCH /api/admin/community/:id/pin — 게시글 공지 고정/해제
DELETE /api/admin/community/:id — 게시글 삭제 (DELETED 상태)
"""
import logging
from fastapi import APIRouter, Depends, Query, HTTPException
from sqlalchemy import select, func, or_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.database import get_db
from app.middleware.auth import require_admin
from app.models.models import Post, User
from app.models.enums import PostStatus
from app.schemas.admin import AdminPostListItem, AdminPostStatusUpdate, AdminPostPinUpdate
from app.schemas.common import SuccessResponse, PaginationMeta

logger = logging.getLogger("bpk.admin.community")

router = APIRouter(prefix="/api/admin/community", tags=["Admin - Community"])


@router.get("", response_model=SuccessResponse[list[AdminPostListItem]])
async def list_posts(
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    search: str = Query("", description="제목·작성자명 검색"),
    board_type: str = Query("", description="게시판 필터 (FREE, QUESTION, INFO, JOB)"),
    status: str = Query("", description="상태 필터 (ACTIVE, HIDDEN, DELETED)"),
    admin: dict = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """관리자 게시글 목록 조회."""
    stmt = select(Post).options(selectinload(Post.author))
    count_stmt = select(func.count(Post.id))

    # 검색
    if search:
        pattern = f"%{search}%"
        search_filter = or_(
            Post.title.ilike(pattern),
        )
        stmt = stmt.where(search_filter)
        count_stmt = count_stmt.where(search_filter)

    # 게시판 필터
    if board_type:
        stmt = stmt.where(Post.board_type == board_type)
        count_stmt = count_stmt.where(Post.board_type == board_type)

    # 상태 필터
    if status:
        stmt = stmt.where(Post.status == status)
        count_stmt = count_stmt.where(Post.status == status)

    total = (await db.execute(count_stmt)).scalar_one()
    total_pages = (total + limit - 1) // limit

    stmt = stmt.order_by(Post.is_pinned.desc(), Post.created_at.desc()).offset((page - 1) * limit).limit(limit)
    result = await db.execute(stmt)
    posts = result.scalars().all()

    items = [
        AdminPostListItem(
            id=p.id,
            board_type=p.board_type.value if hasattr(p.board_type, 'value') else p.board_type,
            title=p.title,
            author_name=p.author.name if p.author else "탈퇴한 회원",
            author_email=p.author.email if p.author else "",
            status=p.status.value if hasattr(p.status, 'value') else p.status,
            is_pinned=p.is_pinned,
            view_count=p.view_count,
            like_count=p.like_count,
            comment_count=p.comment_count,
            created_at=p.created_at,
        )
        for p in posts
    ]

    return SuccessResponse(
        data=items,
        meta=PaginationMeta(
            page=page,
            limit=limit,
            total=total,
            totalPages=total_pages,
            hasNext=page < total_pages,
            hasPrev=page > 1,
        ),
    )


@router.patch("/{post_id}/status")
async def update_post_status(
    post_id: str,
    body: AdminPostStatusUpdate,
    admin: dict = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """관리자 게시글 상태 변경 (ACTIVE / HIDDEN / DELETED)."""
    post = await db.get(Post, post_id)
    if not post:
        raise HTTPException(status_code=404, detail="게시글을 찾을 수 없습니다.")

    if body.status not in ("ACTIVE", "HIDDEN", "DELETED"):
        raise HTTPException(status_code=400, detail="유효하지 않은 상태입니다. (ACTIVE, HIDDEN, DELETED)")

    post.status = PostStatus(body.status)
    await db.commit()
    logger.info("Admin %s changed post %s status to %s", admin["id"], post_id, body.status)

    return SuccessResponse(data={"id": post_id, "status": body.status})


@router.patch("/{post_id}/pin")
async def toggle_post_pin(
    post_id: str,
    body: AdminPostPinUpdate,
    admin: dict = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """관리자 게시글 공지 고정/해제."""
    post = await db.get(Post, post_id)
    if not post:
        raise HTTPException(status_code=404, detail="게시글을 찾을 수 없습니다.")

    post.is_pinned = body.is_pinned
    await db.commit()
    logger.info("Admin %s set post %s pinned=%s", admin["id"], post_id, body.is_pinned)

    return SuccessResponse(data={"id": post_id, "is_pinned": body.is_pinned})


@router.delete("/{post_id}")
async def delete_post(
    post_id: str,
    admin: dict = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """관리자 게시글 삭제 (소프트 삭제 — DELETED 상태로 변경)."""
    post = await db.get(Post, post_id)
    if not post:
        raise HTTPException(status_code=404, detail="게시글을 찾을 수 없습니다.")

    post.status = PostStatus.DELETED
    await db.commit()
    logger.info("Admin %s deleted post %s", admin["id"], post_id)

    return SuccessResponse(data={"id": post_id, "status": "DELETED"})
