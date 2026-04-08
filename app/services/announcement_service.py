"""
BPK Hub — Announcement Service (list, detail, scrap, D-Day logic, admin CRUD)
"""
import logging
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select, func, or_, desc, asc
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.enums import AnnouncementStatus, ScrapTargetType
from app.models.models import Announcement, Scrap

logger = logging.getLogger("bpk.announcement")


class AnnouncementError(Exception):
    """Domain error for announcement operations."""

    def __init__(self, message: str, status_code: int = 400):
        self.message = message
        self.status_code = status_code
        super().__init__(message)


def calculate_d_day(end_date: datetime | None) -> dict:
    """
    Calculate D-Day information from end_date.
    Returns {"d_day": int|None, "label": str|None, "color": str|None}
    
    - D-3 이하: 빨간색 (red)
    - D-7 이하: 주황색 (orange)
    - D-7 초과: 초록색 (green)
    - 마감: 회색 (gray)
    """
    if not end_date:
        return {"d_day": None, "label": None, "color": None}

    now = datetime.now(timezone.utc)
    # Make end_date timezone-aware if it isn't
    if end_date.tzinfo is None:
        end_date = end_date.replace(tzinfo=timezone.utc)

    delta = (end_date - now).days

    if delta < 0:
        return {"d_day": delta, "label": "마감", "color": "gray"}
    elif delta == 0:
        return {"d_day": 0, "label": "D-Day", "color": "red"}
    elif delta <= 3:
        return {"d_day": delta, "label": f"D-{delta}", "color": "red"}
    elif delta <= 7:
        return {"d_day": delta, "label": f"D-{delta}", "color": "orange"}
    else:
        return {"d_day": delta, "label": f"D-{delta}", "color": "green"}


class AnnouncementService:
    """Announcement read + scrap service."""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def list_announcements(
        self,
        *,
        page: int = 1,
        limit: int = 12,
        organization: str | None = None,
        category: str | None = None,
        status: str | None = None,
        search: str | None = None,
        sort_by: str = "end_date",
        sort_order: str = "asc",
        user_id: str | None = None,
    ) -> dict[str, Any]:
        """
        Paginated announcement list with filters.
        Returns {"items": [...], "total": int}.
        """
        base = select(Announcement)

        # Status filter
        if status:
            try:
                base = base.where(Announcement.status == AnnouncementStatus(status))
            except ValueError:
                pass  # invalid status, ignore filter
        else:
            # Default: show OPEN and UPCOMING
            base = base.where(
                Announcement.status.in_([AnnouncementStatus.OPEN, AnnouncementStatus.UPCOMING])
            )

        # Organization filter
        if organization:
            base = base.where(Announcement.organization.ilike(f"%{organization}%"))

        # Category filter
        if category:
            base = base.where(Announcement.category == category)

        # Search (title or content)
        if search:
            search_term = f"%{search}%"
            base = base.where(
                or_(
                    Announcement.title.ilike(search_term),
                    Announcement.content.ilike(search_term),
                    Announcement.organization.ilike(search_term),
                )
            )

        # Count total
        count_query = select(func.count()).select_from(base.subquery())
        total_result = await self.db.execute(count_query)
        total = total_result.scalar() or 0

        # Sorting
        allowed_sort = {"end_date", "created_at", "collected_at", "title", "view_count"}
        if sort_by not in allowed_sort:
            sort_by = "end_date"

        sort_col = getattr(Announcement, sort_by, Announcement.end_date)
        if sort_order == "desc":
            base = base.order_by(desc(sort_col).nulls_last())
        else:
            # end_date ascending: soonest deadline first, NULLs last
            base = base.order_by(asc(sort_col).nulls_last())

        # Pagination
        offset = (page - 1) * limit
        base = base.offset(offset).limit(limit)

        result = await self.db.execute(base)
        announcements = result.scalars().all()

        # Get scrapped IDs if user is logged in
        scrapped_ids: set[str] = set()
        if user_id:
            scrap_result = await self.db.execute(
                select(Scrap.announcement_id).where(
                    Scrap.user_id == user_id,
                    Scrap.target_type == ScrapTargetType.ANNOUNCEMENT,
                    Scrap.announcement_id.isnot(None),
                )
            )
            scrapped_ids = {row[0] for row in scrap_result.all()}

        items = []
        for ann in announcements:
            d_day_info = calculate_d_day(ann.end_date)
            items.append({
                "id": ann.id,
                "title": ann.title,
                "organization": ann.organization,
                "category": ann.category,
                "status": ann.status.value if hasattr(ann.status, "value") else ann.status,
                "start_date": ann.start_date,
                "end_date": ann.end_date,
                "d_day": d_day_info["d_day"],
                "d_day_label": d_day_info["label"],
                "d_day_color": d_day_info["color"],
                "view_count": ann.view_count,
                "is_scrapped": ann.id in scrapped_ids,
                "collected_at": ann.collected_at,
                "created_at": ann.created_at,
            })

        return {"items": items, "total": total}

    async def get_announcement(self, announcement_id: str, user_id: str | None = None) -> dict:
        """Get announcement detail by ID. Increments view_count."""
        result = await self.db.execute(
            select(Announcement).where(Announcement.id == announcement_id)
        )
        announcement = result.scalar_one_or_none()
        if not announcement:
            raise AnnouncementError("공고를 찾을 수 없습니다.", status_code=404)

        # Read all attributes before any flush
        d_day_info = calculate_d_day(announcement.end_date)
        detail = {
            "id": announcement.id,
            "title": announcement.title,
            "organization": announcement.organization,
            "category": announcement.category,
            "content": announcement.content,
            "source_url": announcement.source_url,
            "status": announcement.status.value if hasattr(announcement.status, "value") else announcement.status,
            "start_date": announcement.start_date,
            "end_date": announcement.end_date,
            "d_day": d_day_info["d_day"],
            "d_day_label": d_day_info["label"],
            "d_day_color": d_day_info["color"],
            "view_count": announcement.view_count + 1,
            "is_scrapped": False,
            "collected_at": announcement.collected_at,
            "raw_data": announcement.raw_data,
            "created_at": announcement.created_at,
            "updated_at": announcement.updated_at,
        }

        # Increment view count
        announcement.view_count += 1

        # Check scrap status
        if user_id:
            scrap_result = await self.db.execute(
                select(Scrap).where(
                    Scrap.user_id == user_id,
                    Scrap.target_type == ScrapTargetType.ANNOUNCEMENT,
                    Scrap.announcement_id == announcement_id,
                )
            )
            detail["is_scrapped"] = scrap_result.scalar_one_or_none() is not None

        return detail

    async def toggle_scrap(self, announcement_id: str, user_id: str) -> dict:
        """Toggle scrap for an announcement. Returns {"is_scrapped": bool, "message": str}."""
        # Check announcement exists
        result = await self.db.execute(
            select(Announcement).where(Announcement.id == announcement_id)
        )
        if not result.scalar_one_or_none():
            raise AnnouncementError("공고를 찾을 수 없습니다.", status_code=404)

        # Check existing scrap
        scrap_result = await self.db.execute(
            select(Scrap).where(
                Scrap.user_id == user_id,
                Scrap.target_type == ScrapTargetType.ANNOUNCEMENT,
                Scrap.announcement_id == announcement_id,
            )
        )
        existing_scrap = scrap_result.scalar_one_or_none()

        if existing_scrap:
            # Remove scrap
            await self.db.delete(existing_scrap)
            await self.db.flush()
            return {"is_scrapped": False, "message": "스크랩이 해제되었습니다."}
        else:
            # Add scrap
            new_scrap = Scrap(
                user_id=user_id,
                target_type=ScrapTargetType.ANNOUNCEMENT,
                announcement_id=announcement_id,
            )
            self.db.add(new_scrap)
            await self.db.flush()
            return {"is_scrapped": True, "message": "스크랩에 추가되었습니다."}

    # ── Admin CRUD ───────────────────────────────────────────────────────────

    async def create_announcement(self, data: dict[str, Any]) -> dict[str, Any]:
        """Create a new announcement (admin manual registration)."""
        # Validate status
        try:
            status = AnnouncementStatus(data.get("status", "OPEN"))
        except ValueError:
            raise AnnouncementError(f"유효하지 않은 상태입니다: {data.get('status')}", status_code=400)

        # Check source_url uniqueness
        existing = await self.db.execute(
            select(Announcement).where(Announcement.source_url == data["source_url"])
        )
        if existing.scalar_one_or_none():
            raise AnnouncementError("이미 등록된 source_url입니다.", status_code=409)

        announcement = Announcement(
            title=data["title"],
            source_url=data["source_url"],
            organization=data["organization"],
            category=data.get("category"),
            content=data.get("content"),
            status=status,
            start_date=data.get("start_date"),
            end_date=data.get("end_date"),
            raw_data=data.get("raw_data"),
            collected_at=datetime.now(timezone.utc),
        )
        self.db.add(announcement)
        await self.db.flush()

        # Reload to get DB-generated defaults
        await self.db.refresh(announcement)

        return self._announcement_to_detail(announcement)

    async def update_announcement(self, announcement_id: str, data: dict[str, Any]) -> dict[str, Any]:
        """Update an existing announcement (admin)."""
        result = await self.db.execute(
            select(Announcement).where(Announcement.id == announcement_id)
        )
        announcement = result.scalar_one_or_none()
        if not announcement:
            raise AnnouncementError("공고를 찾을 수 없습니다.", status_code=404)

        updatable = {"title", "organization", "category", "content", "start_date", "end_date"}
        for key in updatable:
            if key in data and data[key] is not None:
                setattr(announcement, key, data[key])

        # Handle status separately for enum conversion
        if "status" in data and data["status"] is not None:
            try:
                announcement.status = AnnouncementStatus(data["status"])
            except ValueError:
                raise AnnouncementError(f"유효하지 않은 상태입니다: {data['status']}", status_code=400)

        self.db.add(announcement)
        await self.db.flush()
        await self.db.refresh(announcement)

        return self._announcement_to_detail(announcement)

    async def delete_announcement(self, announcement_id: str) -> None:
        """Delete an announcement (admin)."""
        result = await self.db.execute(
            select(Announcement).where(Announcement.id == announcement_id)
        )
        announcement = result.scalar_one_or_none()
        if not announcement:
            raise AnnouncementError("공고를 찾을 수 없습니다.", status_code=404)

        await self.db.delete(announcement)
        await self.db.flush()

    def _announcement_to_detail(self, ann: Announcement) -> dict[str, Any]:
        """Convert Announcement ORM to detail dict."""
        d_day_info = calculate_d_day(ann.end_date)
        return {
            "id": ann.id,
            "title": ann.title,
            "organization": ann.organization,
            "category": ann.category,
            "content": ann.content,
            "source_url": ann.source_url,
            "status": ann.status.value if hasattr(ann.status, "value") else ann.status,
            "start_date": ann.start_date,
            "end_date": ann.end_date,
            "d_day": d_day_info["d_day"],
            "d_day_label": d_day_info["label"],
            "d_day_color": d_day_info["color"],
            "view_count": ann.view_count,
            "is_scrapped": False,
            "collected_at": ann.collected_at,
            "raw_data": ann.raw_data,
            "created_at": ann.created_at,
            "updated_at": ann.updated_at,
        }
