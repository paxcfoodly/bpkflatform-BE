"""
BPK Hub — FastAPI Application
식품제조업 커뮤니티 & 포장장비 플랫폼 API
"""
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

from app.core.config import get_settings
from app.core.database import close_db, init_db
from app.core.limiter import limiter
from app.api.v1.endpoints import router as v1_router
from app.api.auth import router as auth_router
from app.api.products import router as products_router
from app.api.products import admin_router as products_admin_router
from app.api.announcements import router as announcements_router
from app.api.announcements import admin_router as announcements_admin_router
from app.api.market import router as market_router
from app.api.inquiries import router as inquiries_router
from app.api.inquiries import admin_router as inquiries_admin_router
from app.api.news import router as news_router
from app.api.news import admin_router as news_admin_router
from app.api.haccp import router as haccp_router
from app.api.community import router as community_router
from app.api.files import router as files_router
from app.api.admin_dashboard import router as admin_dashboard_router
from app.api.my import router as my_router
from app.api.notifications import router as notifications_router
from app.api.admin_users import router as admin_users_router
from app.api.admin_community import router as admin_community_router
from app.tasks.scheduler import setup_scheduler

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
)
logger = logging.getLogger("bpk")

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application startup and shutdown lifecycle."""
    logger.info("🚀 BPK Hub API starting — %s (%s)", settings.APP_VERSION, settings.ENVIRONMENT)

    # ── 프로덕션 필수 환경변수 가드 ──
    if settings.ENVIRONMENT == "production":
        missing = []
        if not settings.JWT_SECRET_KEY:
            missing.append("JWT_SECRET_KEY")
        if not settings.DATABASE_URL or settings.DATABASE_URL.startswith("sqlite"):
            missing.append("DATABASE_URL (PostgreSQL required)")
        if not settings.CORS_ORIGINS or settings.CORS_ORIGINS == ["http://localhost:3000", "http://localhost:3001"]:
            missing.append("CORS_ORIGINS")
        if missing:
            raise RuntimeError(
                f"프로덕션 환경에서 필수 환경변수가 설정되지 않았습니다: {', '.join(missing)}"
            )
    elif not settings.JWT_SECRET_KEY:
        # 개발 환경에서 JWT_SECRET_KEY 미설정 시 기본값 사용
        settings.JWT_SECRET_KEY = "dev-only-secret-do-not-use-in-production"
        logger.warning("⚠️ JWT_SECRET_KEY not set — using dev default (NEVER use in production)")

    # In production, Alembic manages schema migrations — skip create_all to
    # avoid conflicts.  In dev/staging, create tables for quick iteration.
    if settings.ENVIRONMENT != "production":
        await init_db()
        logger.info("📦 init_db: tables ensured (non-production mode)")
    else:
        logger.info("📦 Skipping init_db — production uses Alembic migrations")

    # Start scheduler
    sched = setup_scheduler()
    sched.start()
    logger.info("📅 Scheduler started")

    yield

    # Shutdown
    sched.shutdown(wait=False)
    await close_db()
    logger.info("🛑 BPK Hub API shutdown complete")


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="식품제조업 커뮤니티 & 포장장비 플랫폼 API",
    docs_url="/docs" if settings.DEBUG else None,
    redoc_url="/redoc" if settings.DEBUG else None,
    lifespan=lifespan,
)

# --- Middleware ---

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Rate limiting
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)


# Global exception handler
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.error("Unhandled exception: %s", exc, exc_info=True)
    return JSONResponse(
        status_code=500,
        content={
            "success": False,
            "error": {
                "code": "INTERNAL_ERROR",
                "message": "서버 내부 오류가 발생했습니다.",
                "details": None,
            },
            "meta": {"timestamp": None},
        },
    )


# API version header middleware
@app.middleware("http")
async def add_api_version_header(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-API-Version"] = "v1"
    return response


# --- Routes ---
app.include_router(auth_router)
app.include_router(products_router)
app.include_router(products_admin_router)
app.include_router(announcements_router)
app.include_router(announcements_admin_router)
app.include_router(market_router)
app.include_router(inquiries_router)
app.include_router(inquiries_admin_router)
app.include_router(news_router)
app.include_router(news_admin_router)
app.include_router(v1_router)
app.include_router(haccp_router)
app.include_router(community_router)
app.include_router(files_router)
app.include_router(admin_dashboard_router)
app.include_router(my_router)
app.include_router(notifications_router)
app.include_router(admin_users_router)
app.include_router(admin_community_router)
