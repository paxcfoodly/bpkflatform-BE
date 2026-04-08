"""
BPK Hub — Notification Service (알림 목록·읽음·전체읽음·안읽은수)
"""
import logging

from sqlalchemy import select, func, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.models import Notification

logger = logging.getLogger("bpk.notification")


class NotificationServiceError(Exception):
    """알림 도메인 에러."""

    def __init__(self, message: str, status_code: int = 400):
        self.message = message
        self.status_code = status_code
        super().__init__(message)


class NotificationService:
    """Stateless notification service — db session injected per method."""

    async def list_notifications(
        self,
        db: AsyncSession,
        *,
        user_id: str,
        page: int = 1,
        limit: int = 20,
    ) -> dict:
        """알림 목록 (created_at DESC)."""
        base = select(Notification).where(Notification.user_id == user_id)

        count_q = select(func.count()).select_from(base.subquery())
        total = (await db.execute(count_q)).scalar() or 0

        offset = (page - 1) * limit
        query = base.order_by(Notification.created_at.desc()).offset(offset).limit(limit)
        result = await db.execute(query)
        items = result.scalars().all()

        return {"items": items, "total": total}

    async def mark_read(
        self, db: AsyncSession, *, user_id: str, notification_id: str
    ) -> dict:
        """알림 읽음 처리 (본인 소유 확인)."""
        result = await db.execute(
            select(Notification).where(
                Notification.id == notification_id,
                Notification.user_id == user_id,
            )
        )
        notif = result.scalar_one_or_none()
        if not notif:
            raise NotificationServiceError("알림을 찾을 수 없습니다.", 404)

        notif.is_read = True
        await db.flush()
        logger.info("알림 읽음: user=%s, notification=%s", user_id, notification_id)
        return {"id": notif.id, "is_read": True}

    async def mark_all_read(
        self, db: AsyncSession, *, user_id: str
    ) -> int:
        """전체 읽음 처리 (bulk update)."""
        stmt = (
            update(Notification)
            .where(
                Notification.user_id == user_id,
                Notification.is_read == False,  # noqa: E712
            )
            .values(is_read=True)
        )
        result = await db.execute(stmt)
        await db.flush()
        count = result.rowcount
        logger.info("알림 전체 읽음: user=%s, count=%d", user_id, count)
        return count

    async def get_unread_count(
        self, db: AsyncSession, *, user_id: str
    ) -> int:
        """안 읽은 알림 수."""
        q = select(func.count(Notification.id)).where(
            Notification.user_id == user_id,
            Notification.is_read == False,  # noqa: E712
        )
        count = (await db.execute(q)).scalar() or 0
        return count
