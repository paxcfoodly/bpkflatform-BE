"""
BPK Hub — AI 포장장비 매칭 모듈

Gemini 2.5 Flash Vision AI로 포장 이미지를 분석하여 포장형태 12유형을 분류하고,
매칭 엔진 v3로 537개 장비 DB에서 적합한 장비를 추천한다.

원본 구현: bpk_ai_module (PoC 검증 완료 — 정확도 100%, 평균 비용 ₩0.42/장)
"""
import json
import logging
import tempfile
from pathlib import Path
from typing import Any

from app.core.config import get_settings

logger = logging.getLogger("bpk.ai")
settings = get_settings()

# Lazy imports — bpk_ai_module 구조를 직접 import하지 않고,
# 통합 시 poc/ 디렉토리를 app/ai/ 하위로 복사하여 사용
_analyzer = None
_verifier = None
_match_engine = None


def _get_analyzer():
    """Lazy-init Gemini Vision analyzer."""
    global _analyzer
    if _analyzer is not None:
        return _analyzer

    api_key = settings.GEMINI_API_KEY
    if not api_key:
        logger.warning("GEMINI_API_KEY not set — AI matching unavailable, returning demo response")
        return None

    try:
        from app.ai.vision.gemini_analyzer import GeminiAnalyzer
        _analyzer = GeminiAnalyzer(api_key=api_key)
        logger.info("Gemini Vision analyzer initialized: %s", _analyzer.model_name)
        return _analyzer
    except ImportError as e:
        logger.warning("Gemini analyzer not available: %s", e)
        return None


def _get_verifier():
    """Lazy-init 2차 검증기."""
    global _verifier
    if _verifier is not None:
        return _verifier

    api_key = settings.GEMINI_API_KEY
    if not api_key:
        return None

    try:
        from app.ai.vision.verifier import PackagingVerifier
        _verifier = PackagingVerifier(api_key=api_key)
        logger.info("2차 검증기 initialized")
        return _verifier
    except ImportError as e:
        logger.warning("Verifier not available: %s", e)
        return None


async def analyze_packaging_image(
    front_image_bytes: bytes,
    front_mime_type: str = "image/jpeg",
    back_image_bytes: bytes | None = None,
    back_mime_type: str | None = None,
    unit_weight_g: float | None = None,
    daily_production: int | None = None,
    enable_verification: bool = False,
) -> dict[str, Any]:
    """
    포장 이미지(앞면+뒷면) 분석 → (선택) 2차 검증 → 장비 매칭 전체 파이프라인.

    1. Gemini 2.5 Flash로 포장형태 12유형 분류 (앞면 필수, 뒷면 선택)
    2. (enable_verification=True) 2차 비판적 검증으로 오분류 교정
    3. 매칭 엔진 v3로 537개 장비 DB에서 추천
    4. 유사 견적 121건에서 참고 사례 검색

    뒷면 이미지가 있으면 백심(핀실) 유무를 직접 확인하여 필로우백/삼면실링 구분 정확도 대폭 향상.
    GEMINI_API_KEY 미설정 시 데모 응답 반환.
    """
    analyzer = _get_analyzer()
    if analyzer is None:
        return _demo_response(unit_weight_g, daily_production)

    # Step 1: 이미지 임시 저장 → Vision AI 분석
    suffix = ".jpg" if "jpeg" in front_mime_type else f".{front_mime_type.split('/')[-1]}"
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        tmp.write(front_image_bytes)
        front_tmp_path = tmp.name

    back_tmp_path = None
    if back_image_bytes:
        back_suffix = ".jpg" if back_mime_type and "jpeg" in back_mime_type else f".{(back_mime_type or 'jpeg').split('/')[-1]}"
        with tempfile.NamedTemporaryFile(delete=False, suffix=back_suffix) as tmp:
            tmp.write(back_image_bytes)
            back_tmp_path = tmp.name

    try:
        has_back = back_image_bytes is not None
        result = await analyzer.analyze(
            front_tmp_path,
            back_image_path=back_tmp_path,
        )

        if result.error:
            logger.error("Vision AI analysis failed: %s", result.error)
            return {
                "success": False,
                "error": f"이미지 분석 실패: {result.error}",
            }

        # Step 2: (선택) 2차 검증
        verification_data = None
        final_packaging_type = result.packaging_type
        final_packaging_type_kr = result.packaging_type_kr
        final_confidence = result.confidence

        if enable_verification:
            verifier = _get_verifier()
            if verifier:
                logger.info("2차 검증 시작 (1차: %s, %.0f%%)", result.packaging_type, result.confidence * 100)
                # 2차 검증에도 앞면+뒷면 모두 전달
                all_image_bytes = [front_image_bytes]
                all_mime_types = [front_mime_type]
                if back_image_bytes:
                    all_image_bytes.append(back_image_bytes)
                    all_mime_types.append(back_mime_type or "image/jpeg")

                v_result = await verifier.verify(
                    image_bytes=all_image_bytes[0],
                    mime_type=all_mime_types[0],
                    first_result={
                        "packaging_type": result.packaging_type,
                        "packaging_type_kr": result.packaging_type_kr,
                        "confidence": result.confidence,
                        "reasoning": result.reasoning,
                    },
                    back_image_bytes=back_image_bytes,
                    back_mime_type=back_mime_type,
                )
                verification_data = v_result.to_dict()
                final_packaging_type = v_result.corrected_type
                final_packaging_type_kr = v_result.corrected_type_kr
                final_confidence = v_result.corrected_confidence
                logger.info(
                    "2차 검증 완료: verified=%s, 최종=%s (%.0f%%), 소요=%dms",
                    v_result.verified, final_packaging_type, final_confidence * 100, v_result.latency_ms,
                )

        # Step 3: 매칭 엔진 v3
        analysis_data = {
            "packaging_type": final_packaging_type,
            "packaging_type_kr": final_packaging_type_kr,
            "confidence": final_confidence,
            "estimated_content": result.estimated_content,
            "estimated_size": result.estimated_size,
        }

        try:
            from app.ai.matching.engine_v3 import match_v3, AUTOMATION_KR
            match_result = match_v3(
                analysis_data,
                unit_weight_g=unit_weight_g,
                daily_production=daily_production,
            )

            total_cost = result.estimated_cost_krw
            total_latency = result.latency_ms
            if verification_data:
                total_cost += verification_data.get("cost_krw", 0)
                total_latency += verification_data.get("latency_ms", 0)

            return {
                "success": True,
                "analysis": {
                    "packaging_type": final_packaging_type,
                    "packaging_type_kr": final_packaging_type_kr,
                    "confidence": final_confidence,
                    "reasoning": result.reasoning,
                    "estimated_content": result.estimated_content,
                    "estimated_size": result.estimated_size,
                    "additional_features": result.additional_features,
                    "latency_ms": total_latency,
                    "cost_krw": total_cost,
                    "has_back_image": has_back,
                    "verification_enabled": enable_verification,
                    "verification": verification_data,
                },
                "user_input": {
                    "unit_weight_g": unit_weight_g,
                    "daily_production": daily_production,
                    "automation_level": AUTOMATION_KR.get(
                        match_result.automation_level, "미정"
                    ),
                },
                "matching": {
                    "main_equipment": [
                        {
                            "id": eq.id,
                            "source": eq.source,
                            "name": eq.name,
                            "category_minor": eq.category_minor,
                            "price": eq.price_display,
                            "score": round(eq.match_score, 1),
                            "reasons": eq.match_reasons,
                        }
                        for eq in match_result.main_equipment
                    ],
                    "auxiliary_equipment": [
                        {
                            "id": eq.id,
                            "source": eq.source,
                            "name": eq.name,
                            "category_minor": eq.category_minor,
                            "price": eq.price_display,
                        }
                        for eq in match_result.auxiliary_equipment
                    ],
                    "similar_quotations": [
                        {
                            "id": q.id,
                            "date": q.quote_date,
                            "client": q.client,
                            "item_detail": q.item_detail,
                            "product_type": q.product_type,
                            "bag_size": q.bag_size,
                            "amount": q.amount_display,
                            "relevance_score": q.relevance_score,
                        }
                        for q in match_result.similar_quotations
                    ],
                    "reasoning": match_result.reasoning,
                },
            }
        except ImportError:
            # 매칭 엔진 미설치 — Vision 분석 결과만 반환
            logger.warning("Matching engine not available — returning analysis only")
            return {
                "success": True,
                "analysis": {
                    "packaging_type": result.packaging_type,
                    "packaging_type_kr": result.packaging_type_kr,
                    "confidence": result.confidence,
                    "reasoning": result.reasoning,
                },
                "matching": None,
            }
    finally:
        Path(front_tmp_path).unlink(missing_ok=True)
        if back_tmp_path:
            Path(back_tmp_path).unlink(missing_ok=True)


def _demo_response(
    unit_weight_g: float | None = None,
    daily_production: int | None = None,
) -> dict[str, Any]:
    """GEMINI_API_KEY 미설정 시 데모 응답."""
    return {
        "success": True,
        "demo": True,
        "analysis": {
            "packaging_type": "stand_pouch",
            "packaging_type_kr": "스탠드 파우치 (지퍼백)",
            "confidence": 0.95,
            "reasoning": "데모 응답 — GEMINI_API_KEY를 설정하면 실제 Vision AI 분석이 동작합니다.",
        },
        "user_input": {
            "unit_weight_g": unit_weight_g,
            "daily_production": daily_production,
            "automation_level": "미정",
        },
        "matching": {
            "main_equipment": [
                {
                    "id": 1,
                    "source": "",
                    "name": "보급형 분말계량 삼면포장기 (폭10cm~20cm)",
                    "category_minor": "보급 삼면포장기",
                    "price": "₩2,300,000",
                    "score": 8.0,
                    "reasons": ["포장형태 '스탠드 파우치' 매칭", "데모 데이터"],
                },
            ],
            "auxiliary_equipment": [],
            "similar_quotations": [],
            "reasoning": "데모 모드 — 실 데이터 매칭은 GEMINI_API_KEY 설정 후 동작합니다.",
        },
    }
