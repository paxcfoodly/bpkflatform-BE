"""Gemini 2.5 Flash 기반 포장지 이미지 분석기"""

from google import genai
from google.genai import types
from .base import BaseAnalyzer


class GeminiAnalyzer(BaseAnalyzer):
    """Gemini 2.5 Flash를 사용한 포장 이미지 분석"""

    def __init__(self, api_key: str, model: str = "gemini-2.5-flash"):
        self.client = genai.Client(api_key=api_key)
        self._model = model

    @property
    def model_name(self) -> str:
        return self._model

    async def _call_api(
        self,
        image_bytes_list: list[bytes],
        mime_type_list: list[str],
    ) -> tuple[str, int, int]:
        from app.ai.prompts.packaging_analysis import ANALYSIS_PROMPT

        parts = []
        has_back = len(image_bytes_list) > 1

        # 앞면 이미지
        parts.append(types.Part.from_bytes(data=image_bytes_list[0], mime_type=mime_type_list[0]))
        parts.append(types.Part.from_text(text="[앞면 이미지]"))

        # 뒷면 이미지 (있으면)
        if has_back:
            parts.append(types.Part.from_bytes(data=image_bytes_list[1], mime_type=mime_type_list[1]))
            parts.append(types.Part.from_text(text="[뒷면 이미지]"))

        # 프롬프트
        image_info = "앞면+뒷면 2장이 제공되었습니다. 뒷면에서 백심(핀실/중앙 세로 실링선) 유무를 직접 확인하세요." if has_back else "앞면 1장만 제공되었습니다. 뒷면은 보이지 않으므로 다른 시각적 단서(톱니커팅, 볼록함, 제품 유형 등)로 추론하세요."
        parts.append(types.Part.from_text(text=f"[이미지 정보: {image_info}]\n\n{ANALYSIS_PROMPT}"))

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
                temperature=0.1,
            ),
        )

        text = response.text or ""
        usage = response.usage_metadata
        input_tokens = usage.prompt_token_count if usage else 0
        output_tokens = usage.candidates_token_count if usage else 0

        return text, input_tokens, output_tokens

    def _estimate_cost(self, input_tokens: int, output_tokens: int) -> float:
        """비용 추정 (KRW) - Gemini 2.5 Flash 기준 (2026-04 가격)"""
        # $0.30/1M input, $2.50/1M output (≤200K context)
        usd_cost = (input_tokens * 0.30 / 1_000_000) + (output_tokens * 2.50 / 1_000_000)
        return round(usd_cost * 1450, 2)  # 환율 ~1450 KRW/USD
