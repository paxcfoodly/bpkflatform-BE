# BPK Hub — Backend API

> **FastAPI + SQLAlchemy 2.0 + Python 3.13**  
> 식품제조업 커뮤니티 & 포장장비 플랫폼 REST API

---

## 로컬 환경 세팅

### 1. 사전 준비

- **Python 3.13** 필수 (3.14는 일부 패키지 미지원)
  ```bash
  python3.13 --version  # Python 3.13.x 확인
  ```
  macOS Homebrew: `brew install python@3.13`

### 2. 저장소 클론 + 가상환경 생성

```bash
git clone <repo-url> bpkflatform-BE
cd bpkflatform-BE

# 가상환경 생성
python3.13 -m venv .venv

# 가상환경 활성화
source .venv/bin/activate    # macOS/Linux
# .venv\Scripts\activate     # Windows

# 의존성 설치
pip install -r requirements.txt
```

### 3. 환경변수 설정

`.env.example`을 복사하여 `.env`를 만드세요:

```bash
cp .env.example .env
```

**최소 로컬 실행에 필요한 설정:**

```env
# 필수 — 이것만 있으면 서버 기동 가능
DATABASE_URL=sqlite+aiosqlite:///./dev.db
JWT_SECRET_KEY=any-random-string-for-local-dev
DEBUG=true
ENVIRONMENT=development
```

**외부 API 연동 시 추가 설정 (선택):**

| 변수 | 용도 | 없으면? |
|------|------|--------|
| `GEMINI_API_KEY` | AI 포장형태 분석 | 데모 응답 반환 |
| `RESEND_API_KEY` | 이메일 발송 | 로그만 남기고 DB 저장 |
| `BIZINFO_API_KEY` | 정부 공고 수집 | 수집 안 됨 |
| `KAMIS_CERT_ID` / `KAMIS_CERT_KEY` | 원자재 시세 | 시세 데이터 없음 |
| `HACCP_API_KEY` | HACCP 인증업체 검색 | 검색 안 됨 |
| `S3_*` | 파일 업로드 (Cloudflare R2) | 업로드 실패 |

> 💡 외부 API 키 없이도 서버 기동 + 대부분의 CRUD 기능은 정상 동작합니다.

### 4. 데이터베이스 초기화

**방법 A: dev.db 파일 직접 사용 (권장)**

프로젝트 관리자로부터 `dev.db` 파일을 전달받아 프로젝트 루트에 놓으세요.  
시드 데이터(관리자 계정, 제품 10건, AI 장비 537건 등)가 모두 포함되어 있습니다.

```bash
ls -la dev.db  # 파일 존재 확인
```

**방법 B: 빈 DB에서 시작**

`dev.db` 파일이 없어도 서버 시작 시 테이블이 자동 생성됩니다 (`init_db()`).  
시드 데이터를 넣으려면:

```bash
# 관리자 계정 + 제품 시드 데이터
PYTHONPATH=. .venv/bin/python app/scripts/seed.py
```

### 5. 서버 실행

```bash
# 가상환경 활성화 확인
source .venv/bin/activate

# 서버 시작 (핫 리로드)
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

정상 시작 시:
```
🚀 BPK Hub API starting — 1.0.0 (development)
📦 init_db: tables ensured (non-production mode)
📅 Scheduler started
INFO:     Uvicorn running on http://0.0.0.0:8000
```

### 6. 동작 확인

```bash
# 헬스체크
curl http://localhost:8000/health

# Swagger API 문서 (DEBUG=true일 때만)
open http://localhost:8000/docs
```

### 7. 관리자 계정 (시드 데이터 사용 시)

| 항목 | 값 |
|------|-----|
| 이메일 | `admin@bpkhub.co.kr` |
| 비밀번호 | `Admin1234!` |
| 역할 | ADMIN |

---

## 프로젝트 구조

```
bpkflatform-BE/
├── main.py                  # FastAPI 앱 엔트리포인트
├── app/
│   ├── api/                 # API 라우터 (17개)
│   ├── ai/                  # AI 매칭 모듈 (Vision + 엔진 v3)
│   ├── core/                # 설정, DB, 보안, 캐시, 스토리지
│   ├── middleware/           # 인증 미들웨어
│   ├── models/              # SQLAlchemy ORM 모델 (20개 테이블)
│   ├── schemas/             # Pydantic 스키마
│   ├── services/            # 비즈니스 로직
│   ├── tasks/               # APScheduler 작업
│   └── scripts/             # 시드, 마이그레이션 스크립트
├── alembic/                 # DB 마이그레이션 (프로덕션용)
├── tests/                   # 테스트
├── requirements.txt
├── Dockerfile
├── Procfile
└── runtime.txt              # Python 3.13
```

---

## 주요 명령어

```bash
# 서버 실행 (개발)
uvicorn main:app --reload --port 8000

# 시드 데이터 생성
PYTHONPATH=. .venv/bin/python app/scripts/seed.py

# 테스트 실행
PYTHONPATH=. .venv/bin/python -m pytest tests/

# Alembic 마이그레이션 (프로덕션)
alembic upgrade head
```

---

## 기술 스택

| 영역 | 기술 |
|------|------|
| 프레임워크 | FastAPI 0.115 |
| ORM | SQLAlchemy 2.0 (async) |
| DB | SQLite (개발) / PostgreSQL (프로덕션) |
| 인증 | PyJWT + bcrypt |
| AI | Google Gemini 2.5 Flash |
| 이메일 | Resend |
| 스케줄러 | APScheduler |
| 파일 저장 | Cloudflare R2 (S3 호환) |
