"""Vision AI 분석기 공통 인터페이스"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Optional
import time
import json


@dataclass
class AnalysisResult:
    """이미지 분석 결과"""
    model_name: str
    packaging_type: str
    packaging_type_kr: str
    confidence: float
    reasoning: str
    estimated_content: dict
    estimated_size: dict
    additional_features: list
    suggested_equipment_category: str
    raw_response: str
    latency_ms: int
    input_tokens: int = 0
    output_tokens: int = 0
    estimated_cost_krw: float = 0.0
    error: Optional[str] = None

    def to_dict(self) -> dict:
        return {
            "model_name": self.model_name,
            "packaging_type": self.packaging_type,
            "packaging_type_kr": self.packaging_type_kr,
            "confidence": self.confidence,
            "reasoning": self.reasoning,
            "estimated_content": self.estimated_content,
            "estimated_size": self.estimated_size,
            "additional_features": self.additional_features,
            "suggested_equipment_category": self.suggested_equipment_category,
            "latency_ms": self.latency_ms,
            "input_tokens": self.input_tokens,
            "output_tokens": self.output_tokens,
            "estimated_cost_krw": self.estimated_cost_krw,
            "error": self.error,
        }


class BaseAnalyzer(ABC):
    """Vision AI 분석기 추상 클래스"""

    @property
    @abstractmethod
    def model_name(self) -> str:
        pass

    @abstractmethod
    async def _call_api(
        self,
        image_bytes_list: list[bytes],
        mime_type_list: list[str],
    ) -> tuple[str, int, int]:
        """API 호출. 1장 또는 2장(앞면+뒷면) 이미지 지원.
        Returns (response_text, input_tokens, output_tokens)"""
        pass

    @abstractmethod
    def _estimate_cost(self, input_tokens: int, output_tokens: int) -> float:
        """비용 추정 (KRW)"""
        pass

    async def analyze(
        self,
        image_path: str,
        back_image_path: str | None = None,
    ) -> AnalysisResult:
        """이미지 파일을 분석하여 결과 반환. 뒷면 이미지 선택적 지원."""
        import mimetypes

        mime_type, _ = mimetypes.guess_type(image_path)
        if mime_type is None:
            mime_type = "image/jpeg"

        with open(image_path, "rb") as f:
            image_bytes = f.read()

        image_bytes_list = [image_bytes]
        mime_type_list = [mime_type]

        if back_image_path:
            back_mime, _ = mimetypes.guess_type(back_image_path)
            if back_mime is None:
                back_mime = "image/jpeg"
            with open(back_image_path, "rb") as f:
                back_bytes = f.read()
            image_bytes_list.append(back_bytes)
            mime_type_list.append(back_mime)

        start = time.perf_counter()
        try:
            raw_response, input_tokens, output_tokens = await self._call_api(
                image_bytes_list, mime_type_list
            )
            latency_ms = int((time.perf_counter() - start) * 1000)

            # JSON 파싱 (마크다운 코드블록 제거)
            json_str = raw_response.strip()
            if json_str.startswith("```"):
                lines = json_str.split("\n")
                json_str = "\n".join(lines[1:-1])

            data = json.loads(json_str)
            cost = self._estimate_cost(input_tokens, output_tokens)

            return AnalysisResult(
                model_name=self.model_name,
                packaging_type=data.get("packaging_type", "unknown"),
                packaging_type_kr=data.get("packaging_type_kr", "분류 불가"),
                confidence=data.get("confidence", 0.0),
                reasoning=data.get("reasoning", ""),
                estimated_content=data.get("estimated_content", {}),
                estimated_size=data.get("estimated_size", {}),
                additional_features=data.get("additional_features", []),
                suggested_equipment_category=data.get("suggested_equipment_category", ""),
                raw_response=raw_response,
                latency_ms=latency_ms,
                input_tokens=input_tokens,
                output_tokens=output_tokens,
                estimated_cost_krw=cost,
            )
        except Exception as e:
            latency_ms = int((time.perf_counter() - start) * 1000)
            return AnalysisResult(
                model_name=self.model_name,
                packaging_type="error",
                packaging_type_kr="오류",
                confidence=0.0,
                reasoning="",
                estimated_content={},
                estimated_size={},
                additional_features=[],
                suggested_equipment_category="",
                raw_response=raw_response if 'raw_response' in dir() else str(e),
                latency_ms=latency_ms,
                error=str(e),
            )
