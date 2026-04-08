"""
BPK Hub — Admin User Management API.
GET /api/admin/users — 회원 목록 (검색, 필터, 페이지네이션)
PATCH /api/admin/users/:id/status — 회원 상태 변경 (ACTIVE, SUSPENDED)
PATCH /api/admin/users/:id/role — 회원 역할 변경 (USER, ADMIN)
"""
import logging
from fastapi import APIRouter, Depends, Query, HTTPException
from sqlalchemy import select, func, or_
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.middleware.auth import require_admin
from app.models.models import User
from app.models.enums import UserStatus, UserRole
from app.schemas.admin import AdminUserListItem, AdminUserStatusUpdate, AdminUserRoleUpdate
from app.schemas.common import SuccessResponse, PaginationMeta

logger = logging.getLogger("bpk.admin.users")

router = APIRouter(prefix="/api/admin/users", tags=["Admin - Users"])


@router.get("", response_model=SuccessResponse[list[AdminUserListItem]])
async def list_users(
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    search: str = Query("", description="이름·이메일·회사명 검색"),
    role: str = Query("", description="역할 필터 (USER, ADMIN, SUPER_ADMIN)"),
    status: str = Query("", description="상태 필터 (ACTIVE, SUSPENDED, PENDING, WITHDRAWN)"),
    admin: dict = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """관리자 회원 목록 조회."""
    stmt = select(User)
    count_stmt = select(func.count(User.id))

    # 검색
    if search:
        pattern = f"%{search}%"
        search_filter = or_(
            User.name.ilike(pattern),
            User.email.ilike(pattern),
            User.company_name.ilike(pattern),
        )
        stmt = stmt.where(search_filter)
        count_stmt = count_stmt.where(search_filter)

    # 역할 필터
    if role:
        stmt = stmt.where(User.role == role)
        count_stmt = count_stmt.where(User.role == role)

    # 상태 필터
    if status:
        stmt = stmt.where(User.status == status)
        count_stmt = count_stmt.where(User.status == status)

    total = (await db.execute(count_stmt)).scalar_one()
    total_pages = (total + limit - 1) // limit

    stmt = stmt.order_by(User.created_at.desc()).offset((page - 1) * limit).limit(limit)
    result = await db.execute(stmt)
    users = result.scalars().all()

    items = [AdminUserListItem.model_validate(u) for u in users]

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


@router.patch("/{user_id}/status")
async def update_user_status(
    user_id: str,
    body: AdminUserStatusUpdate,
    admin: dict = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """관리자 회원 상태 변경 (ACTIVE / SUSPENDED)."""
    user = await db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="회원을 찾을 수 없습니다.")

    if body.status not in ("ACTIVE", "SUSPENDED"):
        raise HTTPException(status_code=400, detail="유효하지 않은 상태입니다. (ACTIVE, SUSPENDED)")

    if user.role in (UserRole.ADMIN, UserRole.SUPER_ADMIN) and body.status == "SUSPENDED":
        raise HTTPException(status_code=400, detail="관리자 계정은 정지할 수 없습니다.")

    user.status = UserStatus(body.status)
    await db.commit()
    logger.info("Admin %s changed user %s status to %s", admin["id"], user_id, body.status)

    return SuccessResponse(data={"id": user_id, "status": body.status})


@router.patch("/{user_id}/role")
async def update_user_role(
    user_id: str,
    body: AdminUserRoleUpdate,
    admin: dict = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """관리자 회원 역할 변경 (USER / ADMIN)."""
    user = await db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="회원을 찾을 수 없습니다.")

    if body.role not in ("USER", "ADMIN"):
        raise HTTPException(status_code=400, detail="유효하지 않은 역할입니다. (USER, ADMIN)")

    if user.id == admin["id"]:
        raise HTTPException(status_code=400, detail="자신의 역할은 변경할 수 없습니다.")

    user.role = UserRole(body.role)
    await db.commit()
    logger.info("Admin %s changed user %s role to %s", admin["id"], user_id, body.role)

    return SuccessResponse(data={"id": user_id, "role": body.role})
