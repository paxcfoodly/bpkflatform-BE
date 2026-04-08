"""매칭 엔진 v3 — 사용자 입력(중량+생산량) 기반 정밀 매칭

DB 통합 (2026-04-07): 별도 SQLite(bpk.db) → 메인 DB(ai_equipment, ai_quotations 테이블)로 이관.
동기 sqlite3 모듈로 메인 DB를 직접 조회한다 (read-only, async 불필요).
"""

import re
import sqlite3
import os
from dataclasses import dataclass

from app.core.config import get_settings

_settings = get_settings()

def _get_main_db_path() -> str:
    """메인 DB 경로 추출. SQLite일 때만 사용."""
    url = _settings.DATABASE_URL
    if url.startswith("sqlite"):
        # sqlite+aiosqlite:///./dev.db → ./dev.db
        path = url.split("///", 1)[-1]
        if not os.path.isabs(path):
            # bpkflatform-BE/ 기준 상대경로
            base = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
            path = os.path.join(base, path)
        return path
    raise RuntimeError("match_v3는 현재 SQLite 모드에서만 동기 조회를 지원합니다. PostgreSQL은 async 버전을 사용하세요.")


def get_db() -> sqlite3.Connection:
    """메인 DB에 동기 연결 (read-only 조회용)."""
    conn = sqlite3.connect(_get_main_db_path())
    conn.row_factory = sqlite3.Row
    return conn


# ──────────────────────────────────────────────
# 데이터 모델
# ──────────────────────────────────────────────
@dataclass
class EquipmentMatch:
    id: int
    source: str
    category_major: str
    category_minor: str
    name: str
    price_regular: int | None
    price_sale: int | None
    note: str | None
    match_score: float = 0.0
    match_reasons: list = None

    def __post_init__(self):
        if self.match_reasons is None:
            self.match_reasons = []

    @property
    def price_display(self) -> str:
        if self.price_sale:
            return f"₩{self.price_sale:,}"
        if self.price_regular:
            return f"₩{self.price_regular:,}"
        return "별도 견적"


@dataclass
class QuotationMatch:
    id: int
    quote_date: str | None
    client: str | None
    item_detail: str
    product_type: str | None
    bag_size: str | None
    amount: int | None
    relevance_score: float = 0.0

    @property
    def amount_display(self) -> str:
        return f"₩{self.amount:,}" if self.amount else "미기재"


@dataclass
class MatchResultV3:
    # AI 분석 결과
    packaging_type: str
    packaging_type_kr: str
    content_type: str
    confidence: float
    ai_estimated_size: dict

    # 사용자 입력
    unit_weight_g: float | None
    daily_production: int | None
    automation_level: str        # auto-determined

    # 매칭 결과
    main_equipment: list[EquipmentMatch]
    auxiliary_equipment: list[EquipmentMatch]
    similar_quotations: list[QuotationMatch]
    reasoning: str

    def to_dict(self) -> dict:
        return {
            "packaging_type": self.packaging_type,
            "packaging_type_kr": self.packaging_type_kr,
            "content_type": self.content_type,
            "confidence": self.confidence,
            "unit_weight_g": self.unit_weight_g,
            "daily_production": self.daily_production,
            "automation_level": self.automation_level,
            "reasoning": self.reasoning,
            "main_equipment": [
                {"id": e.id, "source": e.source, "name": e.name,
                 "category_minor": e.category_minor, "price": e.price_display,
                 "score": round(e.match_score, 1), "reasons": e.match_reasons}
                for e in self.main_equipment
            ],
            "auxiliary_equipment": [
                {"id": e.id, "source": e.source, "name": e.name,
                 "category_minor": e.category_minor, "price": e.price_display}
                for e in self.auxiliary_equipment
            ],
            "similar_quotations": [
                {"id": q.id, "date": q.quote_date, "client": q.client,
                 "item": q.item_detail, "product": q.product_type,
                 "bag_size": q.bag_size, "amount": q.amount_display,
                 "score": q.relevance_score}
                for q in self.similar_quotations
            ],
        }


# ──────────────────────────────────────────────
# 자동화 수준 결정
# ──────────────────────────────────────────────
def _determine_automation(daily_production: int | None) -> str:
    """일일 생산량 → 자동화 수준"""
    if daily_production is None:
        return "unknown"
    if daily_production < 500:
        return "manual"       # 수동/반자동
    if daily_production < 3000:
        return "semi_auto"    # 반자동
    if daily_production < 10000:
        return "auto"         # 자동
    return "full_auto"        # 전자동 라인


AUTOMATION_KR = {
    "manual": "수동/반자동",
    "semi_auto": "반자동",
    "auto": "자동",
    "full_auto": "전자동 라인",
    "unknown": "미정",
}


# ──────────────────────────────────────────────
# 봉지 폭(mm) 추정: 중량 기반
# ──────────────────────────────────────────────
def _estimate_bag_width_mm(unit_weight_g: float | None, content_type: str) -> tuple[float, float]:
    """포장 단위 중량 → 예상 봉지 폭 범위 (mm)

    포장 업계 경험치 기반 대략적 추정:
    - 소 (~50g): 폭 80~150mm
    - 중 (~500g): 폭 150~300mm
    - 대 (~2kg): 폭 250~450mm
    - 특대 (~5kg+): 폭 400~700mm
    """
    if unit_weight_g is None:
        return 0, 9999  # 필터링 안 함

    # 액상은 ml 기준이므로 밀도 보정 (대략 1g≈1ml)
    w = unit_weight_g

    if w <= 30:
        return 50, 150
    elif w <= 100:
        return 80, 200
    elif w <= 300:
        return 100, 280
    elif w <= 500:
        return 130, 350
    elif w <= 1000:
        return 150, 420
    elif w <= 2000:
        return 200, 520
    elif w <= 5000:
        return 250, 650
    else:
        return 350, 950


# ──────────────────────────────────────────────
# 장비 제품명에서 폭(mm) 파싱
# ──────────────────────────────────────────────
def _parse_equipment_width(name: str) -> tuple[float | None, float | None]:
    """장비 제품명에서 폭 범위 추출 (mm 통일)

    패턴:
    - (폭10cm~20cm) → 100~200mm
    - (폭 320mm이하) → 0~320mm
    - (롤폭150mm↓) → 0~150mm
    - (롤폭:300mm↓) → 0~300mm
    - (롤:150mm↓) → 0~150mm
    """
    # cm 범위: 폭10cm~20cm
    m = re.search(r"폭\s*(\d+)\s*cm\s*[~～-]\s*(\d+)\s*cm", name)
    if m:
        return float(m.group(1)) * 10, float(m.group(2)) * 10

    # mm 이하: 폭 320mm이하, 롤폭150mm↓, 롤폭:300mm↓
    m = re.search(r"(?:폭|롤폭|롤)\s*[:：]?\s*(\d+)\s*mm\s*[이↓]", name)
    if m:
        return 0, float(m.group(1))

    # mm 범위: 250mm이하
    m = re.search(r"(\d+)\s*mm\s*이하", name)
    if m:
        return 0, float(m.group(1))

    return None, None


# ──────────────────────────────────────────────
# 포장형태별 정밀 매칭 규칙
# ──────────────────────────────────────────────
PACKAGING_RULES: dict[str, dict] = {
    "stand_pouch": {
        "primary_minors": ["최고급 로터리포장기", "최고급 수직포장기"],
        "secondary_minors": ["고급 삼면포장기"],
        "exclude_keywords": ["액상", "스틱", "필로"],
        "auto_upgrade": {  # 생산량에 따른 장비 업그레이드
            "manual": ["보급 삼면포장기"],
            "semi_auto": ["고급 삼면포장기", "최고급 수직포장기"],
            "auto": ["최고급 로터리포장기", "최고급 수직포장기"],
            "full_auto": ["최고급 로터리포장기"],
        },
    },
    "three_side_seal": {
        "primary_minors": ["고급 삼면포장기", "보급 삼면포장기"],
        "secondary_minors": ["수직형 삼면롤 자동포장기"],
        "exclude_keywords": ["액상", "스틱", "고점도"],
        "auto_upgrade": {
            "manual": ["보급 삼면포장기"],
            "semi_auto": ["보급 삼면포장기", "고급 삼면포장기"],
            "auto": ["고급 삼면포장기", "최고급 수직포장기"],
            "full_auto": ["최고급 수직포장기"],
        },
    },
    "vacuum_pack": {
        "primary_minors": ["진공포장 스킨기계"],
        "secondary_minors": [],
        "exclude_keywords": ["스킨포장기 탁상형"],
        "auto_upgrade": {
            "manual": ["진공포장 스킨기계"],
            "semi_auto": ["진공포장 스킨기계"],
            "auto": ["진공포장 스킨기계"],
            "full_auto": ["진공포장 스킨기계"],
        },
    },
    "stick_pack": {
        "primary_minors": ["다열 스틱포장기"],
        "secondary_minors": ["고급 삼면포장기"],
        "include_keywords": ["스틱"],
        "exclude_keywords": [],
        "auto_upgrade": {
            "manual": ["보급 삼면포장기"],
            "semi_auto": ["다열 스틱포장기"],
            "auto": ["다열 스틱포장기"],
            "full_auto": ["다열 스틱포장기"],
        },
    },
    "pillow_bag": {
        "primary_minors": ["수평 필로포장기"],
        "secondary_minors": [],
        "exclude_keywords": [],
        "auto_upgrade": {
            "manual": ["수평 필로포장기"],
            "semi_auto": ["수평 필로포장기"],
            "auto": ["수평 필로포장기"],
            "full_auto": ["수평 필로포장기"],
        },
    },
    "cup_tray_seal": {
        "primary_minors": ["컵실러 용기포장기"],
        "secondary_minors": [],
        "exclude_keywords": [],
        "auto_upgrade": {
            "manual": ["컵실러 용기포장기"],
            "semi_auto": ["컵실러 용기포장기"],
            "auto": ["컵실러 용기포장기"],
            "full_auto": ["컵실러 용기포장기"],
        },
    },
    "can_bottle": {
        "primary_minors": ["캔통조림 캔실러"],
        "secondary_minors": ["병캔실러 캡핑기"],
        "exclude_keywords": ["와인", "향수", "앰플"],
        "auto_upgrade": {
            "manual": ["병캔실러 캡핑기"],
            "semi_auto": ["병캔실러 캡핑기", "캔통조림 캔실러"],
            "auto": ["캔통조림 캔실러"],
            "full_auto": ["캔통조림 캔실러"],
        },
    },
    "tube": {
        "primary_minors": ["충진실링 (PE튜브)"],
        "secondary_minors": [],
        "exclude_keywords": [],
        "auto_upgrade": {
            "manual": ["충진실링 (PE튜브)"],
            "semi_auto": ["충진실링 (PE튜브)"],
            "auto": ["충진실링 (PE튜브)"],
            "full_auto": ["충진실링 (PE튜브)"],
        },
    },
    "mask_pack": {
        "primary_minors": ["충진실링 (마스크팩)"],
        "secondary_minors": [],
        "exclude_keywords": [],
        "auto_upgrade": {
            "manual": ["충진실링 (마스크팩)"],
            "semi_auto": ["충진실링 (마스크팩)"],
            "auto": ["충진실링 (마스크팩)"],
            "full_auto": ["충진실링 (마스크팩)"],
        },
    },
    "spout_pouch": {
        "primary_minors": ["충진기 (스파우트)"],
        "secondary_minors": [],
        "exclude_keywords": [],
        "auto_upgrade": {
            "manual": ["충진기 (스파우트)"],
            "semi_auto": ["충진기 (스파우트)"],
            "auto": ["충진기 (스파우트)"],
            "full_auto": ["충진기 (스파우트)"],
        },
    },
    "liquid_sachet": {
        "primary_minors": ["액상 삼면포장기"],
        "secondary_minors": [],
        "exclude_keywords": [],
        "auto_upgrade": {
            "manual": ["보급 삼면포장기"],
            "semi_auto": ["액상 삼면포장기"],
            "auto": ["액상 삼면포장기"],
            "full_auto": ["액상 삼면포장기"],
        },
    },
    "triangle_teabag": {
        "primary_minors": ["티백 삼각포장기"],
        "secondary_minors": [],
        "exclude_keywords": [],
        "auto_upgrade": {
            "manual": ["티백 삼각포장기"],
            "semi_auto": ["티백 삼각포장기"],
            "auto": ["티백 삼각포장기"],
            "full_auto": ["티백 삼각포장기"],
        },
    },
}


# ──────────────────────────────────────────────
# 메인 매칭 함수
# ──────────────────────────────────────────────
def match_v3(
    analysis_result: dict,
    unit_weight_g: float | None = None,
    daily_production: int | None = None,
    max_main: int = 5,
    max_aux: int = 3,
    max_quotes: int = 3,
) -> MatchResultV3:
    conn = get_db()

    pkg_type = analysis_result.get("packaging_type", "unknown")
    pkg_type_kr = analysis_result.get("packaging_type_kr", "알 수 없음")
    confidence = analysis_result.get("confidence", 0.0)
    content = analysis_result.get("estimated_content", {})
    content_type = content.get("type", "other") if isinstance(content, dict) else "other"
    ai_size = analysis_result.get("estimated_size", {})

    # ── 자동화 수준 결정 ──
    automation = _determine_automation(daily_production)

    # ── 봉지 폭 추정 ──
    bag_min_mm, bag_max_mm = _estimate_bag_width_mm(unit_weight_g, content_type)

    reasoning_parts = []

    # ── Step 1: 포장형태 기반 정밀 매칭 ──
    rules = PACKAGING_RULES.get(pkg_type)
    main_matches = []

    if rules:
        # 생산량에 따른 적합 소분류 결정
        target_minors = rules["auto_upgrade"].get(automation, rules["primary_minors"])
        if not target_minors:
            target_minors = rules["primary_minors"]

        exclude_kws = rules.get("exclude_keywords", [])
        include_kws = rules.get("include_keywords", [])

        # 장비 조회
        placeholders = ",".join(["?" for _ in target_minors])
        rows = conn.execute(f"""
            SELECT * FROM ai_equipment
            WHERE category_minor IN ({placeholders})
            ORDER BY COALESCE(price_sale, price_regular, 999999999)
        """, target_minors).fetchall()

        for row in rows:
            name = row["name"]

            # 제외 키워드 필터
            if any(kw in name for kw in exclude_kws):
                continue

            # 포함 키워드 필터 (설정된 경우)
            if include_kws and not any(kw in name for kw in include_kws):
                continue

            # 폭 기반 필터링
            eq_min, eq_max = _parse_equipment_width(name)
            score = 5.0
            reasons = [f"포장형태 '{pkg_type_kr}' 매칭"]

            if eq_max is not None and unit_weight_g is not None:
                # 장비 폭이 추정 봉지 폭 범위와 겹치는지 확인
                if eq_max < bag_min_mm:
                    continue  # 장비가 너무 작음
                if eq_min is not None and eq_min > bag_max_mm:
                    continue  # 장비가 너무 큼

                # 사이즈 매칭 보너스
                score += 3.0
                reasons.append(f"사이즈 적합 (봉지폭 {bag_min_mm:.0f}~{bag_max_mm:.0f}mm ↔ 장비 ~{eq_max:.0f}mm)")

            if automation != "unknown":
                score += 1.0
                reasons.append(f"자동화수준 '{AUTOMATION_KR[automation]}' 적합")

            eq = EquipmentMatch(
                id=row["id"], source=row["source"],
                category_major=row["category_major"],
                category_minor=row["category_minor"],
                name=row["name"],
                price_regular=row["price_regular"],
                price_sale=row["price_sale"],
                note=row["note"],
                match_score=score,
                match_reasons=reasons,
            )
            main_matches.append(eq)

        main_matches.sort(key=lambda e: (-e.match_score, e.price_sale or e.price_regular or 999999999))
        reasoning_parts.append(f"포장형태 '{pkg_type_kr}' + 자동화 '{AUTOMATION_KR[automation]}' → 후보 {len(main_matches)}개")

    # ── Step 2: 내용물 기반 보조장비 ──
    aux_matches = []
    main_ids = {e.id for e in main_matches}

    content_minors_map = {
        "powder": ["분말 계량공급기"],
        "granule": ["조합식 멀티 계량기", "계량+공급기"],
        "liquid": ["액상 정량충진기", "액상충진기 (스탠드)"],
        "paste": ["액상 정량충진기", "액상충진기 (스탠드)"],
        "solid": ["계량+공급기", "조합식 멀티 계량기"],
    }

    aux_minors = content_minors_map.get(content_type, [])
    if aux_minors:
        placeholders = ",".join(["?" for _ in aux_minors])
        rows = conn.execute(f"""
            SELECT * FROM ai_equipment
            WHERE category_minor IN ({placeholders})
            ORDER BY COALESCE(price_sale, price_regular, 999999999)
        """, aux_minors).fetchall()

        for row in rows:
            if row["id"] in main_ids:
                continue

            # 내용물에 따른 키워드 필터
            name = row["name"]
            if content_type == "paste" and "고점도" not in name:
                continue
            if content_type == "liquid" and "고점도" in name:
                continue

            # 용량 필터 (unit_weight_g 활용)
            if unit_weight_g is not None:
                vol_min = row["volume_min_ml"]
                vol_max = row["volume_max_ml"]
                if vol_min is not None and vol_max is not None:
                    target_ml = unit_weight_g  # 대략 1g≈1ml
                    if target_ml < vol_min or target_ml > vol_max:
                        continue

            eq = EquipmentMatch(
                id=row["id"], source=row["source"],
                category_major=row["category_major"],
                category_minor=row["category_minor"],
                name=row["name"],
                price_regular=row["price_regular"],
                price_sale=row["price_sale"],
                note=row["note"],
            )
            aux_matches.append(eq)

        reasoning_parts.append(f"내용물 '{content_type}' 보조장비 {len(aux_matches)}개")

    # ── Step 3: 유사 견적 검색 (중량/규격 기반 정밀화) ──
    quotes = _find_similar_quotations_v3(conn, pkg_type, content_type, unit_weight_g)
    reasoning_parts.append(f"유사 견적 {len(quotes)}건")

    conn.close()

    return MatchResultV3(
        packaging_type=pkg_type,
        packaging_type_kr=pkg_type_kr,
        content_type=content_type,
        confidence=confidence,
        ai_estimated_size=ai_size,
        unit_weight_g=unit_weight_g,
        daily_production=daily_production,
        automation_level=automation,
        main_equipment=main_matches[:max_main],
        auxiliary_equipment=aux_matches[:max_aux],
        similar_quotations=quotes[:max_quotes],
        reasoning=" / ".join(reasoning_parts),
    )


def _find_similar_quotations_v3(
    conn: sqlite3.Connection,
    packaging_type: str,
    content_type: str,
    unit_weight_g: float | None,
) -> list[QuotationMatch]:
    """유사 견적 v3 — 중량 기반 정밀 매칭"""

    QUOTE_KEYWORDS: dict[str, list[tuple[str, float]]] = {
        "stand_pouch": [("로터리", 1.0), ("파우치", 0.8), ("스탠드", 0.7)],
        "three_side_seal": [("삼면", 1.0), ("수직삼면", 1.0)],
        "vacuum_pack": [("진공", 1.0), ("스킨", 0.8)],
        "stick_pack": [("스틱", 1.0)],
        "pillow_bag": [("필로", 1.0), ("수평", 0.5)],
        "cup_tray_seal": [("컵실러", 1.0), ("용기", 0.7), ("씰링", 0.5)],
        "can_bottle": [("캡핑", 1.0), ("캔실러", 1.0), ("병", 0.6)],
        "tube": [("튜브", 1.0)],
        "mask_pack": [("마스크", 1.0)],
        "spout_pouch": [("스파우트", 1.0)],
        "liquid_sachet": [("액상", 0.8), ("삼면", 0.4)],
        "triangle_teabag": [("티백", 1.0)],
    }

    all_quotes = conn.execute("""
        SELECT * FROM ai_quotations
        WHERE category IN ('포장설비', '자동화설비', '진공포장기', '씰링기')
        ORDER BY quote_date DESC
    """).fetchall()

    results = []
    pkg_kws = QUOTE_KEYWORDS.get(packaging_type, [])

    for row in all_quotes:
        score = 0.0
        text = f"{row['item_detail']} {row['product_type'] or ''} {row['bag_size'] or ''} {row['note'] or ''}".lower()

        for kw, weight in pkg_kws:
            if kw.lower() in text:
                score += weight

        if score <= 0:
            continue

        # 중량 유사도 보너스
        if unit_weight_g is not None and row["product_type"]:
            pt = row["product_type"]
            # 견적의 중량 파싱
            m = re.search(r"(\d+(?:\.\d+)?)\s*(?:g|kg|ml|ℓ)", pt)
            if m:
                q_val = float(m.group(1))
                unit = re.search(r"(g|kg|ml|ℓ)", pt).group(1)
                if unit == "kg":
                    q_val *= 1000
                elif unit == "ℓ":
                    q_val *= 1000

                # 중량 차이 기반 점수 (2배 이내면 보너스)
                ratio = max(q_val, unit_weight_g) / max(min(q_val, unit_weight_g), 1)
                if ratio <= 2:
                    score += 1.5
                elif ratio <= 5:
                    score += 0.5

        results.append(QuotationMatch(
            id=row["id"],
            quote_date=row["quote_date"],
            client=row["client"],
            item_detail=row["item_detail"],
            product_type=row["product_type"],
            bag_size=row["bag_size"],
            amount=row["amount"],
            relevance_score=round(score, 2),
        ))

    results.sort(key=lambda q: -q.relevance_score)
    return results


# ──────────────────────────────────────────────
# 출력
# ──────────────────────────────────────────────
def print_match_v3(result: MatchResultV3):
    print(f"\n{'═'*60}")
    print(f"🏭 장비 매칭 결과 v3 (정밀 매칭)")
    print(f"{'═'*60}")
    print(f"📦 포장형태: {result.packaging_type_kr} ({result.packaging_type})")
    print(f"📋 내용물: {result.content_type}")
    print(f"🎯 AI 신뢰도: {result.confidence:.0%}")

    if result.unit_weight_g:
        print(f"⚖️  포장 단위: {result.unit_weight_g:,.0f}g")
    if result.daily_production:
        print(f"📈 일일 생산량: {result.daily_production:,}개")
    print(f"🤖 자동화 수준: {AUTOMATION_KR.get(result.automation_level, '미정')}")
    print(f"💡 {result.reasoning}")

    print(f"\n🔧 추천 포장 장비 (상위 {len(result.main_equipment)}개):")
    print(f"{'─'*60}")
    for i, eq in enumerate(result.main_equipment, 1):
        print(f"  {i}. [{eq.source}] {eq.name}")
        print(f"     분류: {eq.category_minor} | 가격: {eq.price_display}")
        if eq.match_reasons:
            print(f"     📌 {' | '.join(eq.match_reasons)}")

    if result.auxiliary_equipment:
        print(f"\n⚙️  추천 보조 장비 (상위 {len(result.auxiliary_equipment)}개):")
        print(f"{'─'*60}")
        for i, eq in enumerate(result.auxiliary_equipment, 1):
            print(f"  {i}. [{eq.source}] {eq.name}")
            print(f"     분류: {eq.category_minor} | 가격: {eq.price_display}")

    if result.similar_quotations:
        print(f"\n📄 유사 거래 사례 (상위 {len(result.similar_quotations)}건):")
        print(f"{'─'*60}")
        for i, q in enumerate(result.similar_quotations, 1):
            print(f"  {i}. [{q.quote_date}] {q.client}")
            print(f"     품목: {q.item_detail}")
            print(f"     대상: {q.product_type} | 규격: {q.bag_size}")
            print(f"     금액: {q.amount_display} | 관련도: {q.relevance_score}")
