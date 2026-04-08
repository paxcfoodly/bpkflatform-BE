"""
BPK Hub — HACCP Institution Service (list, detail, regions)
"""
import logging
from typing import Any

from sqlalchemy import select, func, or_
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.models import HaccpInstitution

logger = logging.getLogger("bpk.haccp")


class HaccpError(Exception):
    """Domain error for HACCP operations."""

    def __init__(self, message: str, status_code: int = 400):
        self.message = message
        self.status_code = status_code
        super().__init__(message)


class HaccpService:
    """HACCP certification institution read service."""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def list_institutions(
        self,
        *,
        page: int = 1,
        limit: int = 12,
        region: str | None = None,
        category: str | None = None,
        search: str | None = None,
    ) -> dict[str, Any]:
        """
        Paginated institution list with filters.
        Returns {"items": list[HaccpInstitution], "total": int}.
        """
        base = select(HaccpInstitution).where(HaccpInstitution.is_active == True)  # noqa: E712

        # Region filter (exact match)
        if region:
            base = base.where(HaccpInstitution.region == region)

        # Category filter (exact match)
        if category:
            base = base.where(HaccpInstitution.category == category)

        # Search (ILIKE on name, address, description)
        if search:
            term = f"%{search}%"
            base = base.where(
                or_(
                    HaccpInstitution.name.ilike(term),
                    HaccpInstitution.address.ilike(term),
                    HaccpInstitution.description.ilike(term),
                )
            )

        # Count total
        count_query = select(func.count()).select_from(base.subquery())
        total_result = await self.db.execute(count_query)
        total = total_result.scalar() or 0

        # Order by name
        base = base.order_by(HaccpInstitution.name)

        # Pagination
        offset = (page - 1) * limit
        base = base.offset(offset).limit(limit)

        result = await self.db.execute(base)
        institutions = result.scalars().all()

        return {"items": institutions, "total": total}

    async def get_institution(self, institution_id: str) -> HaccpInstitution:
        """Get institution detail by ID. Raises 404 if not found or inactive."""
        result = await self.db.execute(
            select(HaccpInstitution).where(
                HaccpInstitution.id == institution_id,
                HaccpInstitution.is_active == True,  # noqa: E712
            )
        )
        institution = result.scalar_one_or_none()
        if not institution:
            raise HaccpError("인증기관을 찾을 수 없습니다.", status_code=404)
        return institution

    async def get_regions(self) -> list[dict[str, Any]]:
        """Get distinct regions with institution count (active only)."""
        result = await self.db.execute(
            select(
                HaccpInstitution.region,
                func.count().label("count"),
            )
            .where(
                HaccpInstitution.is_active == True,  # noqa: E712
                HaccpInstitution.region.isnot(None),
            )
            .group_by(HaccpInstitution.region)
            .order_by(HaccpInstitution.region)
        )
        return [{"region": row.region, "count": row.count} for row in result.all()]
