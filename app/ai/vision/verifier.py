"""
2차 검증 모듈 — 1차 Vision AI 분석 결과를 비판적으로 재검토

모듈식 설계: analyzer.py에서 enable/disable 가능.
추후 프리미엄 옵션으로 유료화 가능.
"""
import json
import logging
import time
from dataclasses import dataclass
from typing import Optional

logger = logging.getLogger("bpk.ai.verifier")


@dataclass
class VerificationResult:
    """2차 검증 결과"""
    verified: bool                    # 1차 결과 승인 여부
    original_type: str                # 1차 분류
    corrected_type: str               # 검증 후 최종 분류
    corrected_type_kr: str            # 최종 한글명
    corrected_confidence: float       # 검증 후 confidence
    verification_reasoning: str       # 검증 판단 근거
    issues_found: list[str]           # 발견된 문제점
    latency_ms: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    cost_krw: float = 0.0
    error: Optional[str] = None

    def to_dict(self) -> dict:
        return {
            "verified": self.verified,
            "original_type": self.original_type,
            "corrected_type": self.corrected_type,
            "corrected_type_kr": self.corrected_type_kr,
            "corrected_confidence": self.corrected_confidence,
            "verification_reasoning": self.verification_reasoning,
            "issues_found": self.issues_found,
            "latency_ms": self.latency_ms,
            "input_tokens": self.input_tokens,
            "output_tokens": self.output_tokens,
            "cost_krw": self.cost_krw,
            "error": self.error,
        }


class PackagingVerifier:
    """
    Gemini 기반 2차 검증기.

    사용법:
        verifier = PackagingVerifier(api_key="...", model="gemini-2.5-flash")
        result = await verifier.verify(image_bytes, mime_type, first_analysis)
    """

    def __init__(self, api_key: str, model: str = "gemini-2.5-flash"):
        from google import genai
        self.client = genai.Client(api_key=api_key)
        self._model = model

    async def verify(
        self,
        image_bytes: bytes,
        mime_type: str,
        first_result: dict,
        back_image_bytes: bytes | None = None,
        back_mime_type: str | None = None,
    ) -> VerificationResult:
        """
        1차 분석 결과를 이미지와 함께 2차 검증.

        Args:
            image_bytes: 앞면 이미지 바이트
            mime_type: 앞면 이미지 MIME 타입
            first_result: 1차 분석 결과 dict (packaging_type, confidence, reasoning 등)
            back_image_bytes: 뒷면 이미지 바이트 (선택)
            back_mime_type: 뒷면 이미지 MIME 타입 (선택)

        Returns:
            VerificationResult
        """
        from google.genai import types
        from app.ai.prompts.verification import build_verification_prompt

        prompt_text = build_verification_prompt(first_result)

        parts = []
        parts.append(types.Part.from_bytes(data=image_bytes, mime_type=mime_type))
        parts.append(types.Part.from_text(text="[앞면 이미지]"))
        if back_image_bytes:
            parts.append(types.Part.from_bytes(data=back_image_bytes, mime_type=back_mime_type or "image/jpeg"))
            parts.append(types.Part.from_text(text="[뒷면 이미지]"))
        parts.append(types.Part.from_text(text=prompt_text))

        start = time.perf_counter()
        try:
            response = self.client.models.generate_content(
                model=self._model,
                contents=[
                    types.Content(
                        role="user",
                        parts=parts,
                    )
                ],
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    temperature=0.2,  # 약간 높여서 비판적 사고 유도
                ),
            )

            latency_ms = int((time.perf_counter() - start) * 1000)
            text = response.text or ""
            usage = response.usage_metadata
            input_tokens = usage.prompt_token_count if usage else 0
            output_tokens = usage.candidates_token_count if usage else 0

            # JSON 파싱
            json_str = text.strip()
            if json_str.startswith("```"):
                lines = json_str.split("\n")
                json_str = "\n".join(lines[1:-1])

            data = json.loads(json_str)
            cost = self._estimate_cost(input_tokens, output_tokens)

            result = VerificationResult(
                verified=data.get("verified", True),
                original_type=data.get("original_type", first_result.get("packaging_type", "")),
                corrected_type=data.get("corrected_type", first_result.get("packaging_type", "")),
                corrected_type_kr=data.get("corrected_type_kr", first_result.get("packaging_type_kr", "")),
                corrected_confidence=data.get("corrected_confidence", first_result.get("confidence", 0.0)),
                verification_reasoning=data.get("verification_reasoning", ""),
                issues_found=data.get("issues_found", []),
                latency_ms=latency_ms,
                input_tokens=input_tokens,
                output_tokens=output_tokens,
                cost_krw=cost,
            )

            if not result.verified:
                logger.info(
                    "2차 검증에서 분류 변경: %s → %s (confidence: %.0f%% → %.0f%%)",
                    result.original_type,
                    result.corrected_type,
                    first_result.get("confidence", 0) * 100,
                    result.corrected_confidence * 100,
                )

            return result

        except Exception as e:
            latency_ms = int((time.perf_counter() - start) * 1000)
            logger.error("2차 검증 실패: %s", e, exc_info=True)
            # 검증 실패 시 1차 결과를 그대로 승인 (fail-open)
            return VerificationResult(
                verified=True,
                original_type=first_result.get("packaging_type", ""),
                corrected_type=first_result.get("packaging_type", ""),
                corrected_type_kr=first_result.get("packaging_type_kr", ""),
                corrected_confidence=first_result.get("confidence", 0.0),
                verification_reasoning="2차 검증 실패 — 1차 결과를 그대로 사용합니다.",
                issues_found=[],
                latency_ms=latency_ms,
                error=str(e),
            )

    def _estimate_cost(self, input_tokens: int, output_tokens: int) -> float:
        """비용 추정 (KRW) - Gemini 2.5 Flash 기준 (2026-04 가격)"""
        # $0.30/1M input, $2.50/1M output (≤200K context)
        usd_cost = (input_tokens * 0.30 / 1_000_000) + (output_tokens * 2.50 / 1_000_000)
        return round(usd_cost * 1450, 2)
