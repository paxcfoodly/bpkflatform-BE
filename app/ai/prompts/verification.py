"""2차 검증 프롬프트 — 1차 분석 결과를 비판적으로 재검토"""

from .packaging_analysis import PACKAGING_TYPES

# 유형 목록을 동적으로 생성
_type_table = "\n".join(
    f"| {code} | {label} |" for code, label in PACKAGING_TYPES.items() if code != "unknown"
)

VERIFICATION_PROMPT = f"""당신은 포장 산업 QA 전문가입니다. 동료가 수행한 1차 이미지 분석 결과를 **비판적으로 검증**하세요.

## 1차 분석 결과
- 포장형태: {{packaging_type_kr}} ({{packaging_type}})
- 정확도: {{confidence}}
- 근거: {{reasoning}}

## 원본 이미지
위 이미지를 다시 주의 깊게 관찰하세요.

## 검증 체크리스트
1. **형태 특징 확인**: 1차 분류의 핵심 시각적 특징이 이미지에 실제로 존재하는가?
   - 스탠드 파우치라면 → 바닥 거셋이 있고 자립 가능한가?
   - 필로우백이라면 → 가운데 세로 실링선이 보이는가?
   - 삼면실링이라면 → 3면의 실링선이 확인되는가?
   - 튜브라면 → 짜서 사용하는 형태이고 캡이 있는가?
2. **오분류 가능성**: 더 적합한 다른 유형이 있지 않은가?
3. **confidence 적절성**: 분류에 애매한 요소가 있다면 confidence를 낮춰야 하는가?

## 가능한 포장 유형
| 코드 | 포장 형태 |
|---|---|
{_type_table}

## 응답 형식 (반드시 아래 JSON)

{{{{
  "verified": true 또는 false,
  "original_type": "1차 분류 코드",
  "corrected_type": "검증 후 최종 코드 (변경 없으면 original과 동일)",
  "corrected_type_kr": "최종 한글명",
  "corrected_confidence": 0.0~1.0,
  "verification_reasoning": "검증 판단 근거 (한국어, 2~3문장)",
  "issues_found": ["발견된 문제점 목록 (없으면 빈 배열)"]
}}}}
"""


def build_verification_prompt(first_result: dict) -> str:
    """1차 분석 결과를 삽입하여 검증 프롬프트를 생성."""
    return VERIFICATION_PROMPT.format(
        packaging_type=first_result.get("packaging_type", "unknown"),
        packaging_type_kr=first_result.get("packaging_type_kr", "분류 불가"),
        confidence=first_result.get("confidence", 0.0),
        reasoning=first_result.get("reasoning", ""),
    )
