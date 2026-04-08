"""
BPK Hub — Admin Dashboard API.
GET /api/admin/dashboard — returns aggregated stats for the admin panel.
"""
import logging

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.middleware.auth import require_admin
from app.schemas.admin import DashboardSummary
from app.schemas.common import SuccessResponse
from app.services.admin_service import AdminService

logger = logging.getLogger("bpk.admin.api")

router = APIRouter(prefix="/api/admin", tags=["Admin"])


@router.get("/dashboard", response_model=SuccessResponse[DashboardSummary])
async def get_dashboard(
    admin: dict = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """관리자 대시보드 통계 조회."""
    logger.info("Admin dashboard requested by user=%s", admin["id"])
    service = AdminService(db)
    summary = await service.get_dashboard_summary()
    return SuccessResponse(data=summary)
