"""
BPK Hub — Health Check & AI Matching endpoints.
"""
from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile

from app.core.config import get_settings
from app.core.limiter import limiter
from app.middleware.auth import get_current_user
from app.schemas.common import HealthResponse, SuccessResponse
from app.ai.analyzer import analyze_packaging_image

router = APIRouter()
settings = get_settings()

MAX_AI_IMAGE_SIZE = 10 * 1024 * 1024  # 10MB


@router.get("/health", response_model=SuccessResponse[HealthResponse], tags=["System"])
async def health_check():
    """서버 상태 확인 엔드포인트."""
    return SuccessResponse(
        data=HealthResponse(
            status="ok",
            version=settings.APP_VERSION,
            environment=settings.ENVIRONMENT,
        )
    )


@router.post(
    "/api/ai/match",
    tags=["AI"],
    summary="AI 포장장비 매칭",
    description="포장 이미지(앞면 필수, 뒷면 선택)를 업로드하면 Gemini Vision AI가 포장형태를 분류하고, "
                "537개 장비 DB에서 적합한 장비를 추천합니다. "
                "뒷면 이미지를 함께 업로드하면 실링 구조를 직접 확인하여 분류 정확도가 대폭 향상됩니다. "
                "GEMINI_API_KEY 미설정 시 데모 응답을 반환합니다. "
                "인증 필수, 분당 5회 제한, 이미지당 10MB 제한.",
)
@limiter.limit("5/minute")
async def ai_match(
    request: Request,
    front_image: UploadFile = File(..., description="포장 제품 앞면 이미지"),
    back_image: UploadFile | None = File(None, description="포장 제품 뒷면 이미지 (선택, 권장)"),
    unit_weight_g: float | None = Form(None, description="포장 단위 중량 (g)"),
    daily_production: int | None = Form(None, description="일일 생산량 (개)"),
    enable_verification: bool = Form(False, description="2차 AI 검증 활성화"),
    current_user: dict = Depends(get_current_user),
):
    """앞면+뒷면 이미지 업로드 → Vision AI 분석 → (선택) 2차 검증 → 장비 매칭 → 결과 반환."""
    # 앞면 이미지 읽기 + 크기 검증
    front_bytes = await front_image.read()
    if len(front_bytes) > MAX_AI_IMAGE_SIZE:
        raise HTTPException(status_code=400, detail="앞면 이미지 크기는 10MB 이하여야 합니다.")
    front_mime = front_image.content_type or "image/jpeg"

    # 뒷면 이미지 읽기 + 크기 검증
    back_bytes = None
    back_mime = None
    if back_image is not None:
        back_bytes = await back_image.read()
        if len(back_bytes) > MAX_AI_IMAGE_SIZE:
            raise HTTPException(status_code=400, detail="뒷면 이미지 크기는 10MB 이하여야 합니다.")
        back_mime = back_image.content_type or "image/jpeg"

    result = await analyze_packaging_image(
        front_image_bytes=front_bytes,
        front_mime_type=front_mime,
        back_image_bytes=back_bytes,
        back_mime_type=back_mime,
        unit_weight_g=unit_weight_g,
        daily_production=daily_production,
        enable_verification=enable_verification,
    )
    return SuccessResponse(data=result)
