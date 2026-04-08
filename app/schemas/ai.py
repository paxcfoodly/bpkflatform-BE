"""
BPK Hub — AI 포장장비 매칭 모듈 Schemas

bpk_ai_module 기반 — Gemini 2.5 Flash Vision AI + 매칭 엔진 v3
이미지 업로드 → 포장형태 12유형 분류 → 537개 장비 DB 매칭
"""
from pydantic import BaseModel, Field


# ── 요청 스키마 ────────────────────────────────────────

class AIMatchRequest(BaseModel):
    """AI 장비 매칭 요청 — 이미지는 multipart/form-data로 별도 전송."""
    unit_weight_g: float | None = Field(
        default=None,
        description="포장 단위 중량 (g) — 봉지 폭 추정 + 장비 규격 필터링에 사용",
        examples=[500, 1000],
    )
    daily_production: int | None = Field(
        default=None,
        description="일일 생산량 (개) — 자동화 수준 결정에 사용",
        examples=[1000, 5000],
    )


# ── 응답 스키마 ────────────────────────────────────────

class PackagingAnalysis(BaseModel):
    """Vision AI 포장형태 분석 결과."""
    packaging_type: str = Field(description="포장형태 코드 (stand_pouch, can_bottle 등 12유형)")
    packaging_type_kr: str = Field(description="포장형태 한글명")
    confidence: float = Field(ge=0, le=1, description="분류 신뢰도 (0~1)")
    reasoning: str = Field(description="AI 분류 근거")
    estimated_content: dict | None = Field(default=None, description="추정 내용물 정보")
    estimated_size: dict | None = Field(default=None, description="추정 크기 정보")
    additional_features: list[str] | None = Field(default=None, description="추가 포장 특징")
    latency_ms: int | None = Field(default=None, description="AI 응답 시간 (ms)")
    cost_krw: float | None = Field(default=None, description="분석 비용 (₩)")


class EquipmentRecommendation(BaseModel):
    """추천 장비 1건."""
    id: int
    source: str = Field(description="장비 출처 (코리아팩, 대원오토팩 등)")
    name: str = Field(description="장비명")
    category_minor: str = Field(description="소분류")
    price: str = Field(description="가격 표시 (₩2,300,000 또는 '별도 견적')")
    score: float | None = Field(default=None, description="매칭 점수")
    reasons: list[str] | None = Field(default=None, description="매칭 근거")


class SimilarQuotation(BaseModel):
    """유사 거래 사례 1건."""
    id: int
    date: str | None = Field(default=None, description="견적일")
    client: str | None = Field(default=None, description="거래처")
    item_detail: str = Field(description="품목 상세")
    product_type: str | None = Field(default=None, description="포장 대상물")
    bag_size: str | None = Field(default=None, description="규격")
    amount: str | None = Field(default=None, description="금액 표시")
    relevance_score: float = Field(description="관련도 점수")


class MatchingResult(BaseModel):
    """매칭 엔진 결과."""
    main_equipment: list[EquipmentRecommendation] = Field(description="추천 포장 장비 (상위 5개)")
    auxiliary_equipment: list[EquipmentRecommendation] = Field(description="추천 보조 장비 (상위 3개)")
    similar_quotations: list[SimilarQuotation] = Field(description="유사 거래 사례 (상위 3건)")
    reasoning: str = Field(description="매칭 근거 요약")


class UserInput(BaseModel):
    """사용자 입력 + 자동 결정된 자동화 수준."""
    unit_weight_g: float | None
    daily_production: int | None
    automation_level: str = Field(description="자동화 수준 (수동/반자동/자동/전자동/미정)")


class AIMatchResponse(BaseModel):
    """AI 장비 매칭 전체 응답."""
    success: bool
    demo: bool = Field(default=False, description="데모 모드 여부")
    analysis: PackagingAnalysis
    user_input: UserInput | None = None
    matching: MatchingResult | None = None
    error: str | None = None


# ── 레거시 호환 (기존 텍스트 기반 AI 쿼리) ──────────────

class AIAnalyzeRequest(BaseModel):
    """Legacy: 텍스트 기반 AI 제품 매칭 요청."""
    query: str = Field(
        ...,
        min_length=2,
        max_length=2000,
        description="사용자의 요구사항 또는 제품 관련 질문",
    )
    category: str | None = None
    max_results: int = Field(default=5, ge=1, le=20)


class AIProductMatch(BaseModel):
    """Legacy: 텍스트 기반 매칭 결과 1건."""
    product_id: str
    product_name: str
    score: float = Field(ge=0, le=1)
    reason: str


class AIAnalyzeResponse(BaseModel):
    """Legacy: 텍스트 기반 매칭 응답."""
    query: str
    matches: list[AIProductMatch]
    summary: str
