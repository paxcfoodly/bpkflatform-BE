"""
BPK Hub — Auth Integration Test (full flow)
Uses SQLite for testing with type adapters for PG-specific types.
Tests: signup → verify-email → login → refresh → me → logout → forgot-password → reset-password → account lock
"""
import asyncio
import os
import sys

# Override DATABASE_URL to use SQLite before any imports
os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///./test_auth.db"
os.environ["DEBUG"] = "false"
os.environ["JWT_SECRET_KEY"] = "test-secret-key-for-testing-only"

# Patch PostgreSQL ARRAY → TEXT for SQLite compatibility
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy import Text, event

@event.listens_for(ARRAY, "before_parent_attach")
def receive_before_parent_attach(target, parent):
    """Replace ARRAY columns with TEXT for SQLite testing."""
    if hasattr(parent, 'type') and isinstance(parent.type, ARRAY):
        parent.type = Text()

# Patch the scheduler to not start
import app.tasks.scheduler as sched_mod
sched_mod.setup_scheduler = lambda: type("FakeSched", (), {
    "start": lambda s: None,
    "shutdown": lambda s, **kw: None,
})()

from fastapi import FastAPI
from app.api.auth import router as auth_router
from app.core.database import engine, async_session_factory, Base
from app.models.models import User  # noqa: ensure all models loaded
import app.models.models  # noqa: load all model classes
from httpx import AsyncClient, ASGITransport
from sqlalchemy import select

# Build a minimal test app (no lifespan / scheduler)
test_app = FastAPI()
test_app.include_router(auth_router)


async def run_tests():
    # Create all tables (using SQLite-compatible types)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    print("DB ready", flush=True)

    transport = ASGITransport(app=test_app)
    results = []

    def check(name: str, condition: bool, status: int = 0):
        results.append((name, condition))
        mark = "✅" if condition else "❌"
        print(f"  {mark} {name}", flush=True)

    async with AsyncClient(transport=transport, base_url="http://test") as c:

        # 1. Signup
        r = await c.post("/api/auth/signup", json={
            "email": "test@example.com",
            "password": "Test@1234!",
            "name": "테스트유저",
            "phone": "010-1234-5678",
            "company_name": "테스트회사",
        })
        check("1. signup 201", r.status_code == 201)
        uid = r.json()["data"]["user"]["id"] if r.status_code == 201 else ""

        # 1b. Duplicate
        r = await c.post("/api/auth/signup", json={
            "email": "test@example.com", "password": "Test@1234!", "name": "중복유저",
        })
        check("1b. dup 409", r.status_code == 409)

        # 2. Verify email
        async with async_session_factory() as s:
            res = await s.execute(select(User).where(User.email == "test@example.com"))
            u = res.scalar_one()
            vt = u.email_verify_token
        r = await c.get(f"/api/auth/verify-email?token={vt}")
        check("2. verify-email 200", r.status_code == 200)

        # 3. Login
        r = await c.post("/api/auth/login", json={
            "email": "test@example.com", "password": "Test@1234!",
        })
        check("3. login 200", r.status_code == 200)
        d = r.json()["data"] if r.status_code == 200 else {}
        at = d.get("tokens", {}).get("access_token", "")
        rt = d.get("tokens", {}).get("refresh_token", "")
        check("3a. expires_in=7200", d.get("tokens", {}).get("expires_in") == 7200)
        check("3b. email_verified=true", d.get("user", {}).get("email_verified") is True)

        # 3c. Wrong password
        r = await c.post("/api/auth/login", json={
            "email": "test@example.com", "password": "Wrong@1234",
        })
        check("3c. wrong-pw 401", r.status_code == 401)

        # 4. /me
        r = await c.get("/api/auth/me", headers={"Authorization": f"Bearer {at}"})
        check("4. /me 200", r.status_code == 200)

        # 4b. Unauth /me
        r = await c.get("/api/auth/me")
        check("4b. unauth-me 401", r.status_code == 401)

        # 5. Refresh
        r = await c.post("/api/auth/refresh", json={"refresh_token": rt})
        check("5. refresh 200", r.status_code == 200)
        nrt = r.json()["data"]["refresh_token"] if r.status_code == 200 else ""
        nat = r.json()["data"]["access_token"] if r.status_code == 200 else ""

        # 5b. Old refresh rejected
        r = await c.post("/api/auth/refresh", json={"refresh_token": rt})
        check("5b. old-refresh 401", r.status_code == 401)

        # 6. Forgot password
        r = await c.post("/api/auth/forgot-password", json={"email": "test@example.com"})
        check("6. forgot-pw 200", r.status_code == 200)

        # 6b. Anti-enumeration
        r = await c.post("/api/auth/forgot-password", json={"email": "fake@fake.com"})
        check("6b. anti-enum 200", r.status_code == 200)

        # 7. Reset password
        async with async_session_factory() as s:
            res = await s.execute(select(User).where(User.email == "test@example.com"))
            u = res.scalar_one()
            rst = u.reset_password_token
        r = await c.post("/api/auth/reset-password", json={
            "token": rst, "new_password": "NewPass@5678!",
        })
        check("7. reset-pw 200", r.status_code == 200)

        # 7b. Login with new password
        r = await c.post("/api/auth/login", json={
            "email": "test@example.com", "password": "NewPass@5678!",
        })
        check("7b. login-new-pw 200", r.status_code == 200)
        at2 = r.json()["data"]["tokens"]["access_token"] if r.status_code == 200 else ""

        # 7c. Old password fails
        r = await c.post("/api/auth/login", json={
            "email": "test@example.com", "password": "Test@1234!",
        })
        check("7c. old-pw 401", r.status_code == 401)

        # 8. Logout
        r = await c.post("/api/auth/logout", headers={"Authorization": f"Bearer {at2}"})
        check("8. logout 200", r.status_code == 200)

        # 9. Account lock (5 failures → lock)
        r = await c.post("/api/auth/login", json={
            "email": "test@example.com", "password": "NewPass@5678!",
        })
        assert r.status_code == 200, "Pre-lock login failed"
        for i in range(5):
            r = await c.post("/api/auth/login", json={
                "email": "test@example.com", "password": "wrong!Pass1",
            })
        check("9a. 5th-fail 423", r.status_code == 423)

        r = await c.post("/api/auth/login", json={
            "email": "test@example.com", "password": "NewPass@5678!",
        })
        check("9b. locked-correct-pw 423", r.status_code == 423)

    # Summary
    passed = sum(1 for _, ok in results if ok)
    total = len(results)
    print(flush=True)
    print("=" * 60, flush=True)
    if passed == total:
        print(f"  ALL {passed}/{total} AUTH TESTS PASSED ✅", flush=True)
    else:
        print(f"  {passed}/{total} PASSED, {total - passed} FAILED ❌", flush=True)
    print("=" * 60, flush=True)

    await engine.dispose()
    return passed == total


if __name__ == "__main__":
    import signal
    def _timeout(s, f):
        print("TIMEOUT", flush=True)
        os._exit(1)
    signal.signal(signal.SIGALRM, _timeout)
    signal.alarm(30)

    ok = asyncio.run(run_tests())
    if os.path.exists("test_auth.db"):
        os.remove("test_auth.db")
    sys.exit(0 if ok else 1)
