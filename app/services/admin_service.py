"""
BPK Hub — Admin Dashboard Service.
Aggregation queries for the admin dashboard summary.
"""
import logging

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.models import User, Inquiry, Product, Post
from app.schemas.admin import DashboardSummary, RecentInquiryItem

logger = logging.getLogger("bpk.admin.service")


class AdminService:
    """Admin dashboard business logic."""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_dashboard_summary(self) -> DashboardSummary:
        """Aggregate counts from User, Inquiry, Product, Post tables + recent inquiries."""

        # Count queries — SQLite / PostgreSQL compatible
        users_count = (await self.db.execute(select(func.count(User.id)))).scalar_one()
        inquiries_count = (await self.db.execute(select(func.count(Inquiry.id)))).scalar_one()
        products_count = (await self.db.execute(select(func.count(Product.id)))).scalar_one()
        posts_count = (await self.db.execute(select(func.count(Post.id)))).scalar_one()

        # Total view_count across all products (no daily tracking table, so use cumulative sum)
        today_views_result = (
            await self.db.execute(select(func.coalesce(func.sum(Product.view_count), 0)))
        ).scalar_one()
        today_views = int(today_views_result)

        # Recent 5 inquiries ordered by created_at desc
        recent_stmt = (
            select(Inquiry)
            .order_by(Inquiry.created_at.desc())
            .limit(5)
        )
        recent_result = await self.db.execute(recent_stmt)
        recent_rows = recent_result.scalars().all()

        recent_inquiries = [
            RecentInquiryItem(
                id=inq.id,
                company_name=inq.company_name,
                inquiry_type=inq.type.value,
                status=inq.status.value,
                created_at=inq.created_at,
            )
            for inq in recent_rows
        ]

        logger.info(
            "Dashboard summary: users=%d, inquiries=%d, products=%d, posts=%d, views=%d",
            users_count,
            inquiries_count,
            products_count,
            posts_count,
            today_views,
        )

        return DashboardSummary(
            users_count=users_count,
            inquiries_count=inquiries_count,
            products_count=products_count,
            posts_count=posts_count,
            today_views=today_views,
            recent_inquiries=recent_inquiries,
        )
