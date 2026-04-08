"""
BPK Hub — News Service (async CRUD + business logic)
Follows ProductService patterns: flush-then-reload, domain errors.
"""
import logging
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select, func, or_
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.enums import NewsType
from app.models.models import News

logger = logging.getLogger("bpk.news")


class NewsError(Exception):
    """Domain error for news operations."""

    def __init__(self, message: str, status_code: int = 400):
        self.message = message
        self.status_code = status_code
        super().__init__(message)


class NewsService:
    """News CRUD service using async SQLAlchemy."""

    def __init__(self, db: AsyncSession):
        self.db = db

    # ── List ─────────────────────────────────────────────────────────────

    async def list_news(
        self,
        *,
        page: int = 1,
        limit: int = 12,
        type_filter: str | None = None,
        published_only: bool = True,
        search: str | None = None,
    ) -> dict[str, Any]:
        """
        Paginated news list with filters.
        Returns {"items": [...], "total": int, "page": int, "limit": int}.
        """
        base = select(News)

        if type_filter:
            try:
                base = base.where(News.type == NewsType(type_filter))
            except ValueError:
                pass

        if published_only:
            base = base.where(News.is_published == True)  # noqa: E712

        if search:
            pattern = f"%{search}%"
            base = base.where(
                or_(
                    News.title.ilike(pattern),
                    News.content.ilike(pattern),
                    News.summary.ilike(pattern),
                )
            )

        # Count
        count_q = select(func.count()).select_from(base.subquery())
        total_result = await self.db.execute(count_q)
        total = total_result.scalar() or 0

        # Sort: pinned first, then by created_at desc
        base = base.order_by(News.is_pinned.desc(), News.created_at.desc())

        # Pagination
        offset = (page - 1) * limit
        base = base.offset(offset).limit(limit)

        result = await self.db.execute(base)
        news_list = result.scalars().all()

        items = []
        for n in news_list:
            items.append({
                "id": n.id,
                "type": n.type.value if hasattr(n.type, "value") else n.type,
                "title": n.title,
                "summary": n.summary,
                "thumbnail_url": n.thumbnail_url,
                "is_published": n.is_published,
                "is_pinned": n.is_pinned,
                "view_count": n.view_count,
                "published_at": n.published_at,
                "created_at": n.created_at,
            })

        return {"items": items, "total": total, "page": page, "limit": limit}

    # ── Detail ───────────────────────────────────────────────────────────

    async def get_news(self, news_id: str, increment_view: bool = True) -> dict[str, Any]:
        """Get news by ID. Optionally increments view count."""
        result = await self.db.execute(
            select(News).where(News.id == news_id)
        )
        news = result.scalar_one_or_none()
        if not news:
            raise NewsError("뉴스를 찾을 수 없습니다.", status_code=404)

        if increment_view:
            news.view_count = (news.view_count or 0) + 1
            self.db.add(news)
            await self.db.flush()
            await self.db.refresh(news)

        return self._news_to_detail(news)

    # ── Create ───────────────────────────────────────────────────────────

    async def create_news(self, data: dict[str, Any], author_id: str) -> dict[str, Any]:
        """Create a new news article (admin only)."""
        try:
            news_type = NewsType(data["type"])
        except ValueError:
            raise NewsError(f"유효하지 않은 뉴스 유형입니다: {data['type']}", status_code=400)

        news = News(
            type=news_type,
            title=data["title"],
            content=data["content"],
            summary=data.get("summary"),
            thumbnail_url=data.get("thumbnail_url"),
            is_published=data.get("is_published", False),
            is_pinned=data.get("is_pinned", False),
            author_id=author_id,
        )

        # Auto-set published_at when is_published=True
        if news.is_published:
            news.published_at = datetime.now(timezone.utc)

        self.db.add(news)
        await self.db.flush()
        await self.db.refresh(news)

        return self._news_to_detail(news)

    # ── Update ───────────────────────────────────────────────────────────

    async def update_news(self, news_id: str, data: dict[str, Any]) -> dict[str, Any]:
        """Update an existing news article (admin only)."""
        result = await self.db.execute(
            select(News).where(News.id == news_id)
        )
        news = result.scalar_one_or_none()
        if not news:
            raise NewsError("뉴스를 찾을 수 없습니다.", status_code=404)

        # Handle type separately for enum conversion
        if "type" in data and data["type"] is not None:
            try:
                news.type = NewsType(data["type"])
            except ValueError:
                raise NewsError(f"유효하지 않은 뉴스 유형입니다: {data['type']}", status_code=400)

        # Update scalar fields
        updatable = {"title", "content", "summary", "thumbnail_url", "is_pinned"}
        for key in updatable:
            if key in data and data[key] is not None:
                setattr(news, key, data[key])

        # Handle is_published with auto published_at
        if "is_published" in data and data["is_published"] is not None:
            was_published = news.is_published
            news.is_published = data["is_published"]
            if news.is_published and not was_published:
                news.published_at = datetime.now(timezone.utc)

        self.db.add(news)
        await self.db.flush()
        await self.db.refresh(news)

        return self._news_to_detail(news)

    # ── Delete ───────────────────────────────────────────────────────────

    async def delete_news(self, news_id: str) -> None:
        """Delete a news article (admin only)."""
        result = await self.db.execute(
            select(News).where(News.id == news_id)
        )
        news = result.scalar_one_or_none()
        if not news:
            raise NewsError("뉴스를 찾을 수 없습니다.", status_code=404)

        await self.db.delete(news)
        await self.db.flush()

    # ── Helpers ──────────────────────────────────────────────────────────

    def _news_to_detail(self, n: News) -> dict[str, Any]:
        """Convert News ORM to detail dict."""
        return {
            "id": n.id,
            "type": n.type.value if hasattr(n.type, "value") else n.type,
            "title": n.title,
            "content": n.content,
            "summary": n.summary,
            "thumbnail_url": n.thumbnail_url,
            "is_published": n.is_published,
            "is_pinned": n.is_pinned,
            "author_id": n.author_id,
            "view_count": n.view_count,
            "published_at": n.published_at,
            "created_at": n.created_at,
            "updated_at": n.updated_at,
        }
