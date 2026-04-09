<!-- Parent: ../AGENTS.md -->
<!-- Generated: 2026-04-08 | Updated: 2026-04-08 -->

# BPK Hub — FastAPI Backend

## Purpose

Production REST API for BPK Hub: a food manufacturing community and packaging equipment platform. Serves 17+ API routes across authentication, products, equipment matching (AI-powered), marketplace, inquiries, announcements, news, HACCP, community, notifications, and admin dashboards. Built on FastAPI 0.115 + SQLAlchemy 2.0 async ORM with PostgreSQL (production) / SQLite (development).

## Key Files

| File | Description |
|------|-------------|
| `main.py` | FastAPI application entry point; lifespan lifecycle, middleware (CORS, rate limiting), 17 route inclusions |
| `requirements.txt` | Python dependencies: FastAPI, SQLAlchemy 2.0, asyncpg, PyJWT, bcrypt, Google Gemini, Resend, APScheduler, boto3 |
| `README.md` | Local setup guide, tech stack, seed data initialization |
| `alembic.ini` | Alembic migration config (production schema management) |
| `Dockerfile` | Production container build (Python 3.13) |
| `Procfile` | Railway deployment config |
| `railway.toml` | Railway environment variables |
| `pytest.ini` | Pytest configuration |
| `runtime.txt` | Python 3.13 requirement |

## Subdirectories

| Directory | Purpose |
|-----------|---------|
| `app/` | Main application code (models, schemas, API routes, services, middleware, AI modules) |
| `alembic/` | Database migrations and version control |
| `tests/` | Test suite |
| `scripts/` | Project-level utility scripts |
| `prisma/` | Legacy Prisma schema (reference only) |

## For AI Agents

### Working In This Directory

- **Language**: Python 3.13
- **Framework**: FastAPI (async, Pydantic v2, SQLAlchemy 2.0)
- **Entry point**: `uvicorn main:app --reload` (development)
- **Database**: SQLite locally (`dev.db`), PostgreSQL in production
- **Auth**: JWT tokens (PyJWT + bcrypt)
- **Configuration**: Environment variables in `.env` file

### Testing Requirements

```bash
# Run all tests
PYTHONPATH=. python -m pytest tests/

# Run specific test file
PYTHONPATH=. python -m pytest tests/test_auth.py -v

# Run with coverage
PYTHONPATH=. python -m pytest tests/ --cov=app
```

### Common Patterns

- **Async handlers**: All FastAPI endpoints are async; use `await` for database/external API calls
- **Dependency injection**: Use `Depends()` for auth, DB session, config
- **Error handling**: Global exception handler returns standardized JSON (`success`, `error`, `meta`)
- **Rate limiting**: SlowAPI decorators on sensitive endpoints (auth, inquiries, AI matching)
- **Service layer**: Business logic in `/services/` (not in route handlers)
- **Pydantic schemas**: Request/response validation in `/schemas/`
- **Environment-aware**: DEBUG, ENVIRONMENT, CORS_ORIGINS vary by `.env`

## Dependencies

### Internal

- `app.core` — Configuration, database, security, cache, storage, rate limiting
- `app.models` — SQLAlchemy ORM (17 tables)
- `app.schemas` — Pydantic request/response models
- `app.services` — Business logic (email, auth, CRUD, crawlers)
- `app.api` — FastAPI route handlers (17+ routers)
- `app.ai` — AI matching module (Gemini Vision, matching engine v3)
- `app.middleware` — JWT authentication
- `app.tasks` — APScheduler jobs (announcement collection, price updates)

### External

- **FastAPI** 0.115 — Web framework
- **SQLAlchemy** 2.0 + asyncpg/aiosqlite — Async ORM
- **PyJWT + bcrypt** — Authentication
- **Google Gemini** 2.5 Flash — AI vision analysis (packaging classification)
- **Resend** — Transactional email
- **APScheduler** — Background scheduling
- **boto3** — S3/Cloudflare R2 file storage
- **slowapi** — Rate limiting
- **python-dotenv** — Environment variable management

<!-- MANUAL: -->
