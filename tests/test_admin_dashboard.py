"""
BPK Hub — Admin Dashboard Integration Test
Tests: DashboardSummary schema, AdminService aggregation, route registration.
Uses SQLite in-memory for testing.
"""
import asyncio
import os
import sys

# Override DATABASE_URL to use SQLite before any imports
os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///./test_admin_dashboard.db"
os.environ["DEBUG"] = "false"
os.environ["JWT_SECRET_KEY"] = "test-secret-key-for-testing-only"
os.environ["RESEND_API_KEY"] = ""

# Patch PostgreSQL ARRAY → TEXT for SQLite compatibility
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy import Text, event


@event.listens_for(ARRAY, "before_parent_attach")
def receive_before_parent_attach(target, parent):
    if hasattr(parent, "type") and isinstance(parent.type, ARRAY):
        parent.type = Text()


# Patch the scheduler to not start
import app.tasks.scheduler as sched_mod

sched_mod.setup_scheduler = lambda: type(
    "FakeSched",
    (),
    {"start": lambda s: None, "shutdown": lambda s, **kw: None},
)()

from datetime import datetime, timezone

from app.core.database import engine, Base, async_session_factory
from app.models.enums import (
    UserRole,
    UserStatus,
    InquiryType,
    InquiryStatus,
    ProductStatus,
    PostStatus,
    BoardType,
)
from app.models.models import User, Inquiry, Product, Post, Category
from app.schemas.admin import DashboardSummary, RecentInquiryItem
from app.services.admin_service import AdminService

import app.models.models  # noqa: ensure all models loaded


async def seed_data():
    """Insert seed data for testing."""
    async with async_session_factory() as session:
        # Category (needed for Product FK)
        cat = Category(
            id="cat-test-001",
            name="Test Category",
            slug="test-category",
            description="Test",
        )
        session.add(cat)

        # Users
        admin_user = User(
            id="admin-001",
            email="admin@test.com",
            password_hash="hashed",
            name="Admin",
            role=UserRole.ADMIN,
            status=UserStatus.ACTIVE,
        )
        normal_user = User(
            id="user-001",
            email="user@test.com",
            password_hash="hashed",
            name="User",
            role=UserRole.USER,
            status=UserStatus.ACTIVE,
        )
        session.add_all([admin_user, normal_user])

        # Products
        prod1 = Product(
            id="prod-001",
            category_id="cat-test-001",
            name="Product A",
            slug="product-a",
            description="Desc A",
            author_id="admin-001",
            status=ProductStatus.ACTIVE,
            view_count=150,
        )
        prod2 = Product(
            id="prod-002",
            category_id="cat-test-001",
            name="Product B",
            slug="product-b",
            description="Desc B",
            author_id="admin-001",
            status=ProductStatus.ACTIVE,
            view_count=250,
        )
        session.add_all([prod1, prod2])

        # Inquiries
        now = datetime.now(timezone.utc)
        for i in range(3):
            inq = Inquiry(
                id=f"inq-{i:03d}",
                type=InquiryType.QUOTE,
                status=InquiryStatus.RECEIVED,
                name=f"Inquirer {i}",
                email=f"inq{i}@test.com",
                phone="010-0000-0000",
                company_name=f"Company {i}",
                title=f"Inquiry {i}",
                content=f"Content for inquiry {i}",
                created_at=now,
            )
            session.add(inq)

        # Posts
        post = Post(
            id="post-001",
            board_type=BoardType.FREE,
            title="Test Post",
            content="Post content",
            status=PostStatus.ACTIVE,
            author_id="user-001",
        )
        session.add(post)

        await session.commit()


async def run_tests():
    """Run all admin dashboard tests."""
    # Create tables
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    print("DB ready\n", flush=True)

    results = []

    def check(name: str, condition: bool):
        results.append((name, condition))
        mark = "✅" if condition else "❌"
        print(f"  {mark} {name}", flush=True)

    # ── 1. Schema import check ──────────────────────────────────────────
    print("=== Schema Import ===")
    check("DashboardSummary importable", DashboardSummary is not None)
    check("RecentInquiryItem importable", RecentInquiryItem is not None)

    # Check fields exist
    fields = set(DashboardSummary.model_fields.keys())
    expected_fields = {
        "users_count",
        "inquiries_count",
        "products_count",
        "posts_count",
        "today_views",
        "recent_inquiries",
    }
    check("DashboardSummary has all fields", expected_fields.issubset(fields))
    print()

    # ── 2. Seed data ────────────────────────────────────────────────────
    print("=== Seed Data ===")
    await seed_data()
    print("  Seeded: 2 users, 2 products (views=400), 3 inquiries, 1 post")
    print()

    # ── 3. AdminService.get_dashboard_summary() ─────────────────────────
    print("=== AdminService.get_dashboard_summary() ===")
    async with async_session_factory() as session:
        service = AdminService(session)
        summary = await service.get_dashboard_summary()

        check("users_count == 2", summary.users_count == 2)
        check("inquiries_count == 3", summary.inquiries_count == 3)
        check("products_count == 2", summary.products_count == 2)
        check("posts_count == 1", summary.posts_count == 1)
        check("today_views == 400", summary.today_views == 400)
        check("recent_inquiries length <= 5", len(summary.recent_inquiries) <= 5)
        check("recent_inquiries length == 3", len(summary.recent_inquiries) == 3)

        if summary.recent_inquiries:
            first = summary.recent_inquiries[0]
            check("recent inquiry has id", bool(first.id))
            check("recent inquiry has inquiry_type", bool(first.inquiry_type))
            check("recent inquiry has status", bool(first.status))
    print()

    # ── 4. Route registration check ─────────────────────────────────────
    print("=== Route Registration ===")
    from main import app as main_app

    admin_routes = [
        r.path for r in main_app.routes if "admin/dashboard" in getattr(r, "path", "")
    ]
    check("admin/dashboard route registered", len(admin_routes) > 0)
    if admin_routes:
        print(f"  → Routes found: {admin_routes}")
    print()

    # ── Summary ─────────────────────────────────────────────────────────
    passed = sum(1 for _, ok in results if ok)
    total = len(results)
    print(f"\n{'='*50}")
    print(f"Results: {passed}/{total} passed")
    if passed == total:
        print("✅ All tests passed!")
    else:
        print("❌ Some tests failed")
        for name, ok in results:
            if not ok:
                print(f"  FAIL: {name}")
    print(f"{'='*50}")
    return 0 if passed == total else 1


if __name__ == "__main__":
    code = asyncio.run(run_tests())
    # Cleanup
    try:
        os.unlink("test_admin_dashboard.db")
    except FileNotFoundError:
        pass
    sys.exit(code)
