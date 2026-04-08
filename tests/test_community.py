"""
BPK Hub — Community Integration Tests
Tests: Post CRUD, Comment CRUD (1-depth), Like toggle, Scrap toggle.
Uses SQLite file for testing. Runs via asyncio.run() (same as test_auth_flow.py).
"""
import asyncio
import os
import sys
import signal

# Override DATABASE_URL before any app imports
os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///./test_community.db"
os.environ["DEBUG"] = "false"
os.environ["JWT_SECRET_KEY"] = "test-secret-key-for-community-tests"
os.environ["RESEND_API_KEY"] = ""

# Patch PostgreSQL ARRAY → Text for SQLite
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy import Text, event as sa_event


@sa_event.listens_for(ARRAY, "before_parent_attach")
def receive_before_parent_attach(target, parent):
    if hasattr(parent, "type") and isinstance(parent.type, ARRAY):
        parent.type = Text()


# Patch scheduler
import app.tasks.scheduler as sched_mod
sched_mod.setup_scheduler = lambda: type(
    "FakeSched", (), {"start": lambda s: None, "shutdown": lambda s, **kw: None}
)()

from fastapi import FastAPI
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

from app.api.community import router as community_router
from app.core.database import engine, Base, async_session_factory
from app.core.limiter import limiter

limiter.enabled = False

from app.core.security import create_access_token, hash_password
from app.models.models import User
from app.models.enums import UserRole, UserStatus
import app.models.models  # noqa: load all model classes

from httpx import AsyncClient, ASGITransport

# Build test app
test_app = FastAPI()
test_app.state.limiter = limiter
test_app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
test_app.include_router(community_router)


def _token(user_id: str, role: str = "USER") -> dict:
    token = create_access_token({"sub": user_id, "role": role})
    return {"Authorization": f"Bearer {token}"}


async def _setup_db():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def _teardown_db():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


async def _create_user(uid, email, name, company):
    async with async_session_factory() as session:
        user = User(
            id=uid, email=email,
            password_hash=hash_password("Password1!"),
            name=name, company_name=company,
            role=UserRole.USER, status=UserStatus.ACTIVE,
            email_verified=True,
        )
        session.add(user)
        await session.commit()
        return user


async def _client():
    transport = ASGITransport(app=test_app)
    return AsyncClient(transport=transport, base_url="http://test")


# ── Test Functions ───────────────────────────────────────────────────────────

passed = 0
failed = 0
total = 0


def ok(name):
    global passed, total
    passed += 1
    total += 1
    print(f"  ✅ {total}. {name}")


def fail(name, e):
    global failed, total
    failed += 1
    total += 1
    print(f"  ❌ {total}. {name}: {e}")


async def run_tests():
    global passed, failed, total

    print("\n=== Community Integration Tests ===\n")

    # ── Test 1: Create post ──
    await _setup_db()
    try:
        await _create_user("user-a", "alice@test.com", "앨리스", "테스트식품(주)")
        async with await _client() as c:
            resp = await c.post(
                "/api/community/posts",
                json={"board_type": "FREE", "title": "첫 게시글", "content": "안녕하세요!"},
                headers=_token("user-a"),
            )
            assert resp.status_code == 201
            data = resp.json()["data"]
            assert data["title"] == "첫 게시글"
            assert data["board_type"] == "FREE"
            assert data["author"]["name"] == "앨리스"
        ok("create-post 201")
    except Exception as e:
        fail("create-post", e)
    await _teardown_db()

    # ── Test 2: Auth required ──
    await _setup_db()
    try:
        async with await _client() as c:
            resp = await c.post(
                "/api/community/posts",
                json={"board_type": "FREE", "title": "테스트", "content": "내용"},
            )
            assert resp.status_code == 401
        ok("create-post-no-auth 401")
    except Exception as e:
        fail("create-post-no-auth", e)
    await _teardown_db()

    # ── Test 3: List posts + board_type filter ──
    await _setup_db()
    try:
        await _create_user("user-a", "alice@test.com", "앨리스", "테스트식품(주)")
        async with await _client() as c:
            await c.post("/api/community/posts", json={"board_type": "FREE", "title": "자유 글", "content": "내용"}, headers=_token("user-a"))
            await c.post("/api/community/posts", json={"board_type": "QUESTION", "title": "질문 글", "content": "내용"}, headers=_token("user-a"))

            resp = await c.get("/api/community/posts")
            assert resp.status_code == 200
            assert resp.json()["meta"]["total"] == 2

            resp = await c.get("/api/community/posts?board_type=FREE")
            assert resp.json()["meta"]["total"] == 1
            assert resp.json()["data"][0]["board_type"] == "FREE"
        ok("list-posts + filter")
    except Exception as e:
        fail("list-posts", e)
    await _teardown_db()

    # ── Test 4: Detail + view_count ──
    await _setup_db()
    try:
        await _create_user("user-a", "alice@test.com", "앨리스", "테스트식품(주)")
        async with await _client() as c:
            cr = await c.post("/api/community/posts", json={"board_type": "INFO", "title": "정보 글", "content": "정보 내용"}, headers=_token("user-a"))
            pid = cr.json()["data"]["id"]
            resp = await c.get(f"/api/community/posts/{pid}")
            assert resp.status_code == 200
            assert resp.json()["data"]["view_count"] == 1
        ok("detail + view_count")
    except Exception as e:
        fail("detail", e)
    await _teardown_db()

    # ── Test 5: Update post ──
    await _setup_db()
    try:
        await _create_user("user-a", "alice@test.com", "앨리스", "테스트식품(주)")
        async with await _client() as c:
            cr = await c.post("/api/community/posts", json={"board_type": "FREE", "title": "원본", "content": "원본 내용"}, headers=_token("user-a"))
            pid = cr.json()["data"]["id"]
            resp = await c.put(f"/api/community/posts/{pid}", json={"title": "수정됨"}, headers=_token("user-a"))
            assert resp.status_code == 200
            assert resp.json()["data"]["title"] == "수정됨"
            assert resp.json()["data"]["content"] == "원본 내용"
        ok("update-post")
    except Exception as e:
        fail("update-post", e)
    await _teardown_db()

    # ── Test 6: Update post forbidden (other user) ──
    await _setup_db()
    try:
        await _create_user("user-a", "alice@test.com", "앨리스", "테스트식품(주)")
        await _create_user("user-b", "bob@test.com", "밥", "밥식품(주)")
        async with await _client() as c:
            cr = await c.post("/api/community/posts", json={"board_type": "FREE", "title": "A의 글", "content": "내용"}, headers=_token("user-a"))
            pid = cr.json()["data"]["id"]
            resp = await c.put(f"/api/community/posts/{pid}", json={"title": "B가 수정"}, headers=_token("user-b"))
            assert resp.status_code == 403
        ok("update-forbidden 403")
    except Exception as e:
        fail("update-forbidden", e)
    await _teardown_db()

    # ── Test 7: Delete post (soft) ──
    await _setup_db()
    try:
        await _create_user("user-a", "alice@test.com", "앨리스", "테스트식품(주)")
        async with await _client() as c:
            cr = await c.post("/api/community/posts", json={"board_type": "FREE", "title": "삭제할 글", "content": "내용"}, headers=_token("user-a"))
            pid = cr.json()["data"]["id"]
            resp = await c.delete(f"/api/community/posts/{pid}", headers=_token("user-a"))
            assert resp.status_code == 200
            lst = await c.get("/api/community/posts")
            assert lst.json()["meta"]["total"] == 0
        ok("delete-post soft")
    except Exception as e:
        fail("delete-post", e)
    await _teardown_db()

    # ── Test 8: Delete post forbidden ──
    await _setup_db()
    try:
        await _create_user("user-a", "alice@test.com", "앨리스", "테스트식품(주)")
        await _create_user("user-b", "bob@test.com", "밥", "밥식품(주)")
        async with await _client() as c:
            cr = await c.post("/api/community/posts", json={"board_type": "FREE", "title": "A의 글", "content": "내용"}, headers=_token("user-a"))
            pid = cr.json()["data"]["id"]
            resp = await c.delete(f"/api/community/posts/{pid}", headers=_token("user-b"))
            assert resp.status_code == 403
        ok("delete-forbidden 403")
    except Exception as e:
        fail("delete-forbidden", e)
    await _teardown_db()

    # ── Test 9: Comment CRUD ──
    await _setup_db()
    try:
        await _create_user("user-a", "alice@test.com", "앨리스", "테스트식품(주)")
        async with await _client() as c:
            cr = await c.post("/api/community/posts", json={"board_type": "FREE", "title": "댓글 테스트", "content": "내용"}, headers=_token("user-a"))
            pid = cr.json()["data"]["id"]

            # Create
            resp = await c.post(f"/api/community/posts/{pid}/comments", json={"content": "첫 댓글"}, headers=_token("user-a"))
            assert resp.status_code == 201
            cid = resp.json()["data"]["id"]

            # List
            lst = await c.get(f"/api/community/posts/{pid}/comments")
            assert len(lst.json()["data"]) == 1

            # Update
            resp = await c.put(f"/api/community/comments/{cid}", json={"content": "수정 댓글"}, headers=_token("user-a"))
            assert resp.status_code == 200
            assert resp.json()["data"]["content"] == "수정 댓글"

            # Delete
            resp = await c.delete(f"/api/community/comments/{cid}", headers=_token("user-a"))
            assert resp.status_code == 200
        ok("comment-crud")
    except Exception as e:
        fail("comment-crud", e)
    await _teardown_db()

    # ── Test 10: Reply 1-depth OK, 2-depth rejected ──
    await _setup_db()
    try:
        await _create_user("user-a", "alice@test.com", "앨리스", "테스트식품(주)")
        await _create_user("user-b", "bob@test.com", "밥", "밥식품(주)")
        async with await _client() as c:
            cr = await c.post("/api/community/posts", json={"board_type": "QUESTION", "title": "질문", "content": "내용"}, headers=_token("user-a"))
            pid = cr.json()["data"]["id"]

            c1 = await c.post(f"/api/community/posts/{pid}/comments", json={"content": "원 댓글"}, headers=_token("user-a"))
            c1_id = c1.json()["data"]["id"]

            # 1-depth reply OK
            c2 = await c.post(f"/api/community/posts/{pid}/comments", json={"content": "대댓글", "parent_id": c1_id}, headers=_token("user-b"))
            assert c2.status_code == 201
            c2_id = c2.json()["data"]["id"]

            # 2-depth reply rejected
            c3 = await c.post(f"/api/community/posts/{pid}/comments", json={"content": "2단계", "parent_id": c2_id}, headers=_token("user-a"))
            assert c3.status_code == 400
        ok("reply 1-depth OK, 2-depth 400")
    except Exception as e:
        fail("reply-depth", e)
    await _teardown_db()

    # ── Test 11: Comment forbidden (other user) ──
    await _setup_db()
    try:
        await _create_user("user-a", "alice@test.com", "앨리스", "테스트식품(주)")
        await _create_user("user-b", "bob@test.com", "밥", "밥식품(주)")
        async with await _client() as c:
            cr = await c.post("/api/community/posts", json={"board_type": "FREE", "title": "글", "content": "내용"}, headers=_token("user-a"))
            pid = cr.json()["data"]["id"]
            cmt = await c.post(f"/api/community/posts/{pid}/comments", json={"content": "A 댓글"}, headers=_token("user-a"))
            cid = cmt.json()["data"]["id"]

            resp = await c.put(f"/api/community/comments/{cid}", json={"content": "B가 수정"}, headers=_token("user-b"))
            assert resp.status_code == 403

            resp = await c.delete(f"/api/community/comments/{cid}", headers=_token("user-b"))
            assert resp.status_code == 403
        ok("comment-forbidden 403")
    except Exception as e:
        fail("comment-forbidden", e)
    await _teardown_db()

    # ── Test 12: Like toggle ──
    await _setup_db()
    try:
        await _create_user("user-a", "alice@test.com", "앨리스", "테스트식품(주)")
        async with await _client() as c:
            cr = await c.post("/api/community/posts", json={"board_type": "FREE", "title": "좋아요", "content": "내용"}, headers=_token("user-a"))
            pid = cr.json()["data"]["id"]

            resp = await c.post(f"/api/community/posts/{pid}/like", headers=_token("user-a"))
            assert resp.json()["data"]["is_liked"] is True
            assert resp.json()["data"]["like_count"] == 1

            resp = await c.post(f"/api/community/posts/{pid}/like", headers=_token("user-a"))
            assert resp.json()["data"]["is_liked"] is False
            assert resp.json()["data"]["like_count"] == 0
        ok("like-toggle")
    except Exception as e:
        fail("like-toggle", e)
    await _teardown_db()

    # ── Test 13: Scrap toggle ──
    await _setup_db()
    try:
        await _create_user("user-a", "alice@test.com", "앨리스", "테스트식품(주)")
        async with await _client() as c:
            cr = await c.post("/api/community/posts", json={"board_type": "FREE", "title": "스크랩", "content": "내용"}, headers=_token("user-a"))
            pid = cr.json()["data"]["id"]

            resp = await c.post(f"/api/community/posts/{pid}/scrap", headers=_token("user-a"))
            assert resp.json()["data"]["is_scrapped"] is True

            resp = await c.post(f"/api/community/posts/{pid}/scrap", headers=_token("user-a"))
            assert resp.json()["data"]["is_scrapped"] is False
        ok("scrap-toggle")
    except Exception as e:
        fail("scrap-toggle", e)
    await _teardown_db()

    # ── Test 14: Search ──
    await _setup_db()
    try:
        await _create_user("user-a", "alice@test.com", "앨리스", "테스트식품(주)")
        async with await _client() as c:
            await c.post("/api/community/posts", json={"board_type": "FREE", "title": "포장기 관련", "content": "내용"}, headers=_token("user-a"))
            await c.post("/api/community/posts", json={"board_type": "FREE", "title": "다른 주제", "content": "포장기 언급"}, headers=_token("user-a"))
            await c.post("/api/community/posts", json={"board_type": "FREE", "title": "무관", "content": "무관"}, headers=_token("user-a"))

            resp = await c.get("/api/community/posts?search=포장기")
            assert resp.json()["meta"]["total"] == 2
        ok("search-filter")
    except Exception as e:
        fail("search-filter", e)
    await _teardown_db()

    # ── Test 15: Full flow ──
    await _setup_db()
    try:
        await _create_user("user-a", "alice@test.com", "앨리스", "테스트식품(주)")
        await _create_user("user-b", "bob@test.com", "밥", "밥식품(주)")
        ha = _token("user-a")
        hb = _token("user-b")
        async with await _client() as c:
            # Create
            r = await c.post("/api/community/posts", json={"board_type": "JOB", "title": "구인합니다", "content": "포장기 기술자"}, headers=ha)
            assert r.status_code == 201
            pid = r.json()["data"]["id"]

            # List
            r = await c.get("/api/community/posts?board_type=JOB")
            assert r.json()["meta"]["total"] == 1

            # Detail
            r = await c.get(f"/api/community/posts/{pid}")
            assert r.json()["data"]["view_count"] == 1

            # Update
            r = await c.put(f"/api/community/posts/{pid}", json={"title": "구인 (수정)"}, headers=ha)
            assert r.json()["data"]["title"] == "구인 (수정)"

            # Comment
            r = await c.post(f"/api/community/posts/{pid}/comments", json={"content": "지원합니다!"}, headers=hb)
            assert r.status_code == 201
            cid = r.json()["data"]["id"]

            # Reply
            r = await c.post(f"/api/community/posts/{pid}/comments", json={"content": "연락드리겠습니다", "parent_id": cid}, headers=ha)
            assert r.status_code == 201

            # Like
            r = await c.post(f"/api/community/posts/{pid}/like", headers=hb)
            assert r.json()["data"]["is_liked"] is True

            # Scrap
            r = await c.post(f"/api/community/posts/{pid}/scrap", headers=hb)
            assert r.json()["data"]["is_scrapped"] is True

            # Delete
            r = await c.delete(f"/api/community/posts/{pid}", headers=ha)
            assert r.status_code == 200

            # Verify deleted
            r = await c.get(f"/api/community/posts/{pid}")
            assert r.status_code == 404
        ok("full-flow")
    except Exception as e:
        fail("full-flow", e)
    await _teardown_db()

    # ── Summary ──
    await engine.dispose()
    print(f"\n{'='*60}")
    if failed == 0:
        print(f"  ALL {passed}/{total} COMMUNITY TESTS PASSED ✅")
    else:
        print(f"  {passed}/{total} passed, {failed} FAILED ❌")
    print(f"{'='*60}\n")
    return failed == 0


if __name__ == "__main__":
    def _timeout(s, f):
        print("TIMEOUT", flush=True)
        os._exit(1)
    signal.signal(signal.SIGALRM, _timeout)
    signal.alarm(60)

    ok_result = asyncio.run(run_tests())
    if os.path.exists("test_community.db"):
        os.remove("test_community.db")
    sys.exit(0 if ok_result else 1)
