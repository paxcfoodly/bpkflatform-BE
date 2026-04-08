"""
BPK Hub — MyPage Service (스크랩·문의내역·게시글·프로필·알림설정)
"""
import logging
from datetime import datetime, timezone

from sqlalchemy import select, func, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.security import hash_password, verify_password
from app.models.enums import (
    BoardType,
    InquiryStatus,
    InquiryType,
    PostStatus,
    ScrapTargetType,
    UserStatus,
)
from app.models.models import (
    Inquiry,
    Notification,
    NotificationSetting,
    Post,
    Scrap,
    User,
)

logger = logging.getLogger("bpk.my")


class MyServiceError(Exception):
    """마이페이지 도메인 에러."""

    def __init__(self, message: str, status_code: int = 400):
        self.message = message
        self.status_code = status_code
        super().__init__(message)


class MyService:
    """Stateless my-page service — db session injected per method."""

    # ── Summary ──────────────────────────────────────────────────────────

    async def get_summary(self, db: AsyncSession, *, user_id: str) -> dict:
        """마이페이지 요약: 스크랩/문의/게시글/안읽은알림 건수."""
        scrap_q = select(func.count(Scrap.id)).where(Scrap.user_id == user_id)
        inquiry_q = select(func.count(Inquiry.id)).where(Inquiry.user_id == user_id)
        post_q = select(func.count(Post.id)).where(
            Post.author_id == user_id, Post.status == PostStatus.ACTIVE
        )
        notif_q = select(func.count(Notification.id)).where(
            Notification.user_id == user_id, Notification.is_read == False  # noqa: E712
        )

        scrap_count = (await db.execute(scrap_q)).scalar() or 0
        inquiry_count = (await db.execute(inquiry_q)).scalar() or 0
        post_count = (await db.execute(post_q)).scalar() or 0
        unread_count = (await db.execute(notif_q)).scalar() or 0

        return {
            "scrap_count": scrap_count,
            "inquiry_count": inquiry_count,
            "post_count": post_count,
            "unread_notification_count": unread_count,
        }

    # ── Scraps ───────────────────────────────────────────────────────────

    async def get_scraps(
        self,
        db: AsyncSession,
        *,
        user_id: str,
        target_type: str | None = None,
        page: int = 1,
        limit: int = 20,
    ) -> dict:
        """스크랩 목록 (selectinload로 announcement/product/post 관계 로드)."""
        base = select(Scrap).where(Scrap.user_id == user_id)

        if target_type:
            try:
                base = base.where(Scrap.target_type == ScrapTargetType(target_type))
            except ValueError:
                raise MyServiceError(f"유효하지 않은 스크랩 유형입니다: {target_type}", 400)

        # Count total
        count_q = select(func.count()).select_from(base.subquery())
        total = (await db.execute(count_q)).scalar() or 0

        # Paginate + eager load all 3 relations
        offset = (page - 1) * limit
        query = (
            base.order_by(Scrap.created_at.desc())
            .offset(offset)
            .limit(limit)
            .options(
                selectinload(Scrap.announcement),
                selectinload(Scrap.product),
                selectinload(Scrap.post),
            )
        )
        result = await db.execute(query)
        scraps = result.scalars().all()

        items = []
        for s in scraps:
            target = None
            if s.target_type == ScrapTargetType.ANNOUNCEMENT and s.announcement:
                target = {"id": s.announcement.id, "title": s.announcement.title, "type": "ANNOUNCEMENT"}
            elif s.target_type == ScrapTargetType.PRODUCT and s.product:
                target = {"id": s.product.id, "title": s.product.name, "type": "PRODUCT"}
            elif s.target_type == ScrapTargetType.POST and s.post:
                target = {"id": s.post.id, "title": s.post.title, "type": "POST"}
            items.append({
                "id": s.id,
                "target_type": s.target_type,
                "target": target,
                "created_at": s.created_at,
            })

        return {"items": items, "total": total}

    async def delete_scrap(
        self, db: AsyncSession, *, user_id: str, scrap_id: str
    ) -> None:
        """본인 소유 스크랩 삭제."""
        result = await db.execute(
            select(Scrap).where(Scrap.id == scrap_id, Scrap.user_id == user_id)
        )
        scrap = result.scalar_one_or_none()
        if not scrap:
            raise MyServiceError("스크랩을 찾을 수 없습니다.", 404)
        await db.delete(scrap)
        await db.flush()
        logger.info("스크랩 삭제: user=%s, scrap=%s", user_id, scrap_id)

    # ── Inquiries ────────────────────────────────────────────────────────

    async def get_inquiries(
        self,
        db: AsyncSession,
        *,
        user_id: str,
        inquiry_type: str | None = None,
        status: str | None = None,
        page: int = 1,
        limit: int = 20,
    ) -> dict:
        """내 문의 목록."""
        base = select(Inquiry).where(Inquiry.user_id == user_id)

        if inquiry_type:
            try:
                base = base.where(Inquiry.type == InquiryType(inquiry_type))
            except ValueError:
                raise MyServiceError(f"유효하지 않은 문의 유형입니다: {inquiry_type}", 400)

        if status:
            try:
                base = base.where(Inquiry.status == InquiryStatus(status))
            except ValueError:
                raise MyServiceError(f"유효하지 않은 상태입니다: {status}", 400)

        count_q = select(func.count()).select_from(base.subquery())
        total = (await db.execute(count_q)).scalar() or 0

        offset = (page - 1) * limit
        query = base.order_by(Inquiry.created_at.desc()).offset(offset).limit(limit)
        result = await db.execute(query)
        items = result.scalars().all()

        return {"items": items, "total": total}

    async def get_inquiry(
        self, db: AsyncSession, *, user_id: str, inquiry_id: str
    ) -> Inquiry:
        """내 문의 상세 (본인 소유 확인)."""
        result = await db.execute(
            select(Inquiry).where(Inquiry.id == inquiry_id, Inquiry.user_id == user_id)
        )
        inquiry = result.scalar_one_or_none()
        if not inquiry:
            raise MyServiceError("문의를 찾을 수 없습니다.", 404)
        return inquiry

    # ── Posts ─────────────────────────────────────────────────────────────

    async def get_posts(
        self,
        db: AsyncSession,
        *,
        user_id: str,
        board_type: str | None = None,
        page: int = 1,
        limit: int = 20,
    ) -> dict:
        """내 게시글 목록."""
        base = select(Post).where(
            Post.author_id == user_id, Post.status == PostStatus.ACTIVE
        )

        if board_type:
            try:
                base = base.where(Post.board_type == BoardType(board_type))
            except ValueError:
                raise MyServiceError(f"유효하지 않은 게시판 유형입니다: {board_type}", 400)

        count_q = select(func.count()).select_from(base.subquery())
        total = (await db.execute(count_q)).scalar() or 0

        offset = (page - 1) * limit
        query = base.order_by(Post.created_at.desc()).offset(offset).limit(limit)
        result = await db.execute(query)
        items = result.scalars().all()

        return {"items": items, "total": total}

    # ── Profile ──────────────────────────────────────────────────────────

    async def get_profile(
        self, db: AsyncSession, *, user_id: str
    ) -> User:
        """내 프로필 정보 조회."""
        result = await db.execute(select(User).where(User.id == user_id))
        user = result.scalar_one_or_none()
        if not user:
            raise MyServiceError("사용자를 찾을 수 없습니다.", 404)
        return user

    async def update_profile(
        self,
        db: AsyncSession,
        *,
        user_id: str,
        data: dict,
    ) -> User:
        """프로필 수정 (name/phone/company_name)."""
        result = await db.execute(select(User).where(User.id == user_id))
        user = result.scalar_one_or_none()
        if not user:
            raise MyServiceError("사용자를 찾을 수 없습니다.", 404)

        update_fields = {}
        for field in ("name", "phone", "company_name"):
            val = data.get(field)
            if val is not None:
                update_fields[field] = val

        if not update_fields:
            return user

        for k, v in update_fields.items():
            setattr(user, k, v)
        await db.flush()
        logger.info("프로필 수정: user=%s, fields=%s", user_id, list(update_fields.keys()))
        return user

    # ── Password ─────────────────────────────────────────────────────────

    async def change_password(
        self,
        db: AsyncSession,
        *,
        user_id: str,
        current_password: str,
        new_password: str,
    ) -> None:
        """비밀번호 변경 — verify_password 확인 후 hash_password로 변경, commit 필수."""
        result = await db.execute(select(User).where(User.id == user_id))
        user = result.scalar_one_or_none()
        if not user:
            raise MyServiceError("사용자를 찾을 수 없습니다.", 404)

        if not verify_password(current_password, user.password_hash):
            raise MyServiceError("현재 비밀번호가 일치하지 않습니다.", 400)

        user.password_hash = hash_password(new_password)
        await db.commit()
        logger.info("비밀번호 변경: user=%s", user_id)

    # ── Account Deletion ─────────────────────────────────────────────────

    async def delete_account(
        self,
        db: AsyncSession,
        *,
        user_id: str,
        password: str,
        reason: str | None = None,
    ) -> None:
        """회원 탈퇴 — verify_password 확인 후 soft delete (WITHDRAWN)."""
        result = await db.execute(select(User).where(User.id == user_id))
        user = result.scalar_one_or_none()
        if not user:
            raise MyServiceError("사용자를 찾을 수 없습니다.", 404)

        if not verify_password(password, user.password_hash):
            raise MyServiceError("비밀번호가 일치하지 않습니다.", 400)

        user.status = UserStatus.WITHDRAWN
        user.withdraw_reason = reason
        user.withdrawn_at = datetime.now(timezone.utc)
        await db.commit()
        logger.info("회원 탈퇴: user=%s", user_id)

    # ── Notification Settings ────────────────────────────────────────────

    async def get_notification_settings(
        self, db: AsyncSession, *, user_id: str
    ) -> NotificationSetting:
        """알림 설정 조회 — get_or_create 패턴 (없으면 기본값 자동 생성)."""
        result = await db.execute(
            select(NotificationSetting).where(
                NotificationSetting.user_id == user_id
            )
        )
        setting = result.scalar_one_or_none()
        if setting is None:
            setting = NotificationSetting(user_id=user_id)
            db.add(setting)
            await db.flush()
            logger.info("알림 설정 자동 생성: user=%s", user_id)
        return setting

    async def update_notification_settings(
        self,
        db: AsyncSession,
        *,
        user_id: str,
        data: dict,
    ) -> NotificationSetting:
        """알림 설정 변경 — upsert."""
        setting = await self.get_notification_settings(db, user_id=user_id)

        for field in (
            "email_notification",
            "announcement_alert",
            "price_alert",
            "comment_reply_alert",
            "inquiry_status_alert",
        ):
            val = data.get(field)
            if val is not None:
                setattr(setting, field, val)

        await db.flush()
        logger.info("알림 설정 변경: user=%s", user_id)
        return setting
