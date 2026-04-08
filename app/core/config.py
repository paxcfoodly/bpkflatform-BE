"""
BPK Hub — Application Settings
Pydantic Settings for environment variable management.
"""
from pydantic_settings import BaseSettings
from pydantic import Field
from functools import lru_cache


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # App
    APP_NAME: str = "BPK Hub API"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = False
    ENVIRONMENT: str = "development"  # development | staging | production

    # Server
    HOST: str = "0.0.0.0"
    PORT: int = 8000

    # Database (Supabase PostgreSQL)
    DATABASE_URL: str = "sqlite+aiosqlite:///./dev.db"

    # JWT
    JWT_SECRET_KEY: str = ""
    JWT_ALGORITHM: str = "HS256"
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = 120  # 2 hours
    JWT_REFRESH_TOKEN_EXPIRE_DAYS: int = 14  # 14 days

    # CORS
    CORS_ORIGINS: list[str] = [
        "http://localhost:3000",
        "http://localhost:3001",
    ]

    # Email (Resend)
    RESEND_API_KEY: str = ""
    EMAIL_FROM: str = "noreply@bpkhub.co.kr"
    INQUIRY_ADMIN_EMAIL: str = "info@bpkhub.co.kr"

    # Gemini AI (for AI matching module)
    GEMINI_API_KEY: str = ""

    # Rate Limiting
    RATE_LIMIT_DEFAULT: str = "100/minute"
    RATE_LIMIT_AUTH: str = "10/minute"
    RATE_LIMIT_INQUIRY: str = "3/10minutes"

    # Frontend
    FRONTEND_URL: str = "http://localhost:3000"

    # Account Lock
    ACCOUNT_LOCK_MINUTES: int = 30
    ACCOUNT_LOCK_MAX_ATTEMPTS: int = 5

    # File Upload
    MAX_IMAGE_SIZE_MB: int = 10
    MAX_DOCUMENT_SIZE_MB: int = 20

    # Bizinfo API (기업마당)
    BIZINFO_API_KEY: str = ""
    BIZINFO_API_URL: str = "https://www.bizinfo.go.kr/uss/rss/bizinfoApi.do"

    # KAMIS API (농산물유통정보)
    KAMIS_CERT_ID: str = ""
    KAMIS_CERT_KEY: str = ""
    KAMIS_API_URL: str = "http://www.kamis.or.kr/service/price/xml.do"

    # HACCP 인증업체 API (공공데이터포털)
    HACCP_API_KEY: str = ""
    HACCP_API_URL: str = "https://apis.data.go.kr/B553748/CertCompanyListService2/getCertCompanyListService2"

    # S3-compatible Storage (Cloudflare R2 / AWS S3)
    S3_ENDPOINT_URL: str = ""
    S3_ACCESS_KEY_ID: str = ""
    S3_SECRET_ACCESS_KEY: str = ""
    S3_BUCKET_NAME: str = "bpkhub-uploads"
    S3_REGION: str = "auto"
    S3_PUBLIC_URL: str = ""

    model_config = {
        "env_file": ".env",
        "env_file_encoding": "utf-8",
        "case_sensitive": True,
    }


@lru_cache
def get_settings() -> Settings:
    """Cached settings instance."""
    return Settings()
