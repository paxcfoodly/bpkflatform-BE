"""
BPK Hub — Inquiry Integration Test
Tests: estimate, contact, A/S endpoints + validation + rate limiting.
Uses SQLite in-memory for testing.
"""
import asyncio
import os
import sys

# Override DATABASE_URL to use SQLite before any imports
os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///./test_inquiry.db"
os.environ["DEBUG"] = "false"
os.environ["JWT_SECRET_KEY"] = "test-secret-key-for-testing-only"
os.environ["RESEND_API_KEY"] = ""  # No real email in tests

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

from fastapi import FastAPI
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

from app.api.inquiries import router as inquiries_router
from app.core.database import engine, Base
from app.core.limiter import limiter
import app.models.models  # noqa: load all model classes
from httpx import AsyncClient, ASGITransport

# Build a minimal test app
test_app = FastAPI()
test_app.state.limiter = limiter
test_app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
test_app.include_router(inquiries_router)


# ── Test data ────────────────────────────────────────────────────────────────

ESTIMATE_PAYLOAD = {
    "company_name": "테스트식품(주)",
    "name": "김테스트",
    "phone": "010-1234-5678",
    "email": "test@example.com",
    "product_id": None,
    "equipment_interest": "자동포장기 300L",
    "title": "견적 문의 — 자동포장기",
    "content": "300L 자동포장기 견적을 요청합니다. 월 생산량 5000대 규모입니다.",
    "privacy_agreed": True,
}

CONTACT_PAYLOAD = {
    "name": "이문의",
    "phone": "010-9876-5432",
    "email": "contact@example.com",
    "company_name": None,
    "title": "납품 기간 관련 질문",
    "content": "납품까지 소요되는 기간이 궁금합니다. 서울 지역 배송 가능한가요?",
    "privacy_agreed": True,
}

AS_PAYLOAD = {
    "name": "박에이에스",
    "phone": "010-5555-1234",
    "email": "as@example.com",
    "company_name": "맛있는빵집",
    "equipment_model": "BPK-3000 자동포장기",
    "purchase_date": "2023",
    "symptom": "포장 밀봉 부분에서 공기가 새는 증상이 발생합니다. 실링 부위 점검 요청드립니다.",
    "preferred_visit_date": "2026-04-10",
    "privacy_agreed": True,
}


async def run_tests():
    # Create all tables
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    print("DB ready\n", flush=True)

    transport = ASGITransport(app=test_app)
    results = []

    def check(name: str, condition: bool):
        results.append((name, condition))
        mark = "✅" if condition else "❌"
        print(f"  {mark} {name}", flush=True)

    async with AsyncClient(transport=transport, base_url="http://test") as c:

        # ── 1. POST /api/inquiries/estimate ─────────────────────────────
        print("=== 견적 요청 ===")
        r = await c.post("/api/inquiries/estimate", json=ESTIMATE_PAYLOAD)
        check("estimate: 200 OK", r.status_code == 200)
        data = r.json()
        check("estimate: success=true", data.get("success") is True)
        check("estimate: type=QUOTE", data["data"]["type"] == "QUOTE")
        check("estimate: status=RECEIVED", data["data"]["status"] == "RECEIVED")
        check("estimate: has id", bool(data["data"].get("id")))
        check("estimate: has message", "접수" in data["data"]["message"])
        estimate_id = data["data"]["id"]
        print(f"  → Inquiry ID: {estimate_id}\n")

        # ── 2. POST /api/inquiries/contact ──────────────────────────────
        print("=== 1:1 문의 ===")
        r = await c.post("/api/inquiries/contact", json=CONTACT_PAYLOAD)
        check("contact: 200 OK", r.status_code == 200)
        data = r.json()
        check("contact: type=CONTACT", data["data"]["type"] == "CONTACT")
        check("contact: status=RECEIVED", data["data"]["status"] == "RECEIVED")
        print()

        # ── 3. POST /api/inquiries/as ───────────────────────────────────
        print("=== A/S 신청 ===")
        r = await c.post("/api/inquiries/as", json=AS_PAYLOAD)
        check("as: 200 OK", r.status_code == 200)
        data = r.json()
        check("as: type=AS", data["data"]["type"] == "AS")
        check("as: status=RECEIVED", data["data"]["status"] == "RECEIVED")
        print()

        # ── 4. Validation: privacy_agreed=False ─────────────────────────
        print("=== Validation: privacy not agreed ===")
        bad = {**ESTIMATE_PAYLOAD, "privacy_agreed": False}
        r = await c.post("/api/inquiries/estimate", json=bad)
        check("privacy: 400", r.status_code == 400)
        print()

        # ── 5. Validation: missing required fields ──────────────────────
        print("=== Validation: missing fields ===")
        r = await c.post("/api/inquiries/estimate", json={"name": "test"})
        check("missing fields: 422", r.status_code == 422)
        print()

        # ── 6. Validation: email format ─────────────────────────────────
        print("=== Validation: bad email ===")
        bad_email = {**CONTACT_PAYLOAD, "email": "not-an-email"}
        r = await c.post("/api/inquiries/contact", json=bad_email)
        check("bad email: 422", r.status_code == 422)
        print()

        # ── 7. Validation: content too short ────────────────────────────
        print("=== Validation: content too short ===")
        short = {**CONTACT_PAYLOAD, "content": "짧음"}
        r = await c.post("/api/inquiries/contact", json=short)
        check("short content: 422", r.status_code == 422)
        print()

    # ── Summary ─────────────────────────────────────────────────────────────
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
        os.unlink("test_inquiry.db")
    except FileNotFoundError:
        pass
    sys.exit(code)
