"""
BPK Hub — Seed Script
카테고리 + 제품 시드 데이터 삽입.
실행: cd bpkflatform-BE && python -m app.scripts.seed
"""
import asyncio
import logging
import sys
from pathlib import Path

# Ensure project root is importable
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from sqlalchemy import select
from app.core.database import async_session_factory, init_db
from app.models.enums import ProductStatus, UserRole, UserStatus
from app.models.models import Category, Product, ProductImage, User, HaccpInstitution
from app.core.security import hash_password

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
logger = logging.getLogger("bpk.seed")


# ── Seed Data ────────────────────────────────────────────────────────────────

CATEGORIES = [
    {
        "id": "cat-vacuum",
        "name": "진공포장기",
        "slug": "vacuum-packer",
        "description": "식품의 신선도를 유지하는 진공포장 장비",
        "sort_order": 1,
    },
    {
        "id": "cat-nitrogen",
        "name": "질소충진포장기",
        "slug": "nitrogen-filler",
        "description": "질소가스를 충진하여 제품의 산화를 방지하는 포장 장비",
        "sort_order": 2,
    },
    {
        "id": "cat-sealer",
        "name": "실링기/밴드실러",
        "slug": "sealer",
        "description": "열접착 방식의 봉함 장비",
        "sort_order": 3,
    },
    {
        "id": "cat-labeler",
        "name": "라벨러/인쇄기",
        "slug": "labeler",
        "description": "제품 라벨 부착 및 인쇄 장비",
        "sort_order": 4,
    },
    {
        "id": "cat-weigher",
        "name": "계량/충전기",
        "slug": "weigher-filler",
        "description": "정량 계량 및 충전 장비",
        "sort_order": 5,
    },
    {
        "id": "cat-conveyor",
        "name": "컨베이어/이송장비",
        "slug": "conveyor",
        "description": "생산라인 이송 및 컨베이어 시스템",
        "sort_order": 6,
    },
]

ADMIN_USER = {
    "id": "admin-seed-001",
    "email": "admin@bpkhub.co.kr",
    "password_hash": "",  # filled at runtime
    "name": "BPK 관리자",
    "phone": "010-1234-5678",
    "company_name": "베스트팩코리아",
    "role": UserRole.ADMIN,
    "status": UserStatus.ACTIVE,
    "email_verified": True,
}

PRODUCTS = [
    # ── 진공포장기 ──
    {
        "id": "prod-vac-001",
        "category_id": "cat-vacuum",
        "name": "BPK-V500 탁상형 진공포장기",
        "slug": "bpk-v500-tabletop-vacuum",
        "subtitle": "소규모 식품공장에 최적화된 탁상형 진공포장기",
        "description": (
            "BPK-V500은 소규모 식품제조업체를 위한 탁상형 진공포장기입니다. "
            "컴팩트한 사이즈에 강력한 진공펌프를 탑재하여 떡, 육가공품, 수산물 등 "
            "다양한 식품의 신선도를 오래 유지할 수 있습니다. "
            "HACCP 인증 대응 스테인리스 바디, 디지털 제어판, 자동 진공도 조절 기능을 제공합니다."
        ),
        "thumbnail_url": "/images/products/bpk-v500-thumb.jpg",
        "status": ProductStatus.ACTIVE,
        "specs": {
            "모델명": "BPK-V500",
            "진공펌프": "20m³/h 로터리 펌프",
            "챔버 크기": "500 x 400 x 150mm",
            "실링 길이": "500mm (더블 실링)",
            "전원": "단상 220V / 60Hz",
            "소비전력": "1.5kW",
            "외형치수": "680 x 560 x 480mm",
            "중량": "85kg",
            "재질": "STS 304 스테인리스",
        },
        "price": 3500000,
        "price_label": "견적문의",
        "ai_keywords": ["진공포장", "탁상형", "소규모", "떡포장", "육가공", "HACCP"],
        "sort_order": 1,
        "images": [
            {"url": "/images/products/bpk-v500-01.jpg", "alt_text": "BPK-V500 정면"},
            {"url": "/images/products/bpk-v500-02.jpg", "alt_text": "BPK-V500 작동 모습"},
        ],
    },
    {
        "id": "prod-vac-002",
        "category_id": "cat-vacuum",
        "name": "BPK-V800 스탠드형 진공포장기",
        "slug": "bpk-v800-stand-vacuum",
        "subtitle": "중·대규모 생산라인용 고성능 진공포장기",
        "description": (
            "BPK-V800은 중대규모 식품공장에 적합한 스탠드형 진공포장기입니다. "
            "대형 챔버와 듀얼 실링 바를 갖추어 대용량 포장이 가능하며, "
            "가스충진(MAP) 기능을 옵션으로 추가할 수 있습니다. "
            "PLC 제어로 최대 10개 프로그램을 저장하여 다품종 포장에 최적입니다."
        ),
        "thumbnail_url": "/images/products/bpk-v800-thumb.jpg",
        "status": ProductStatus.ACTIVE,
        "specs": {
            "모델명": "BPK-V800",
            "진공펌프": "40m³/h 로터리 펌프",
            "챔버 크기": "800 x 600 x 200mm",
            "실링 길이": "800mm (듀얼 실링)",
            "전원": "삼상 380V / 60Hz",
            "소비전력": "3.0kW",
            "외형치수": "1050 x 780 x 1020mm",
            "중량": "230kg",
            "재질": "STS 304 스테인리스",
            "옵션": "MAP 가스충진, 프린터 연동",
        },
        "price": 8500000,
        "price_label": "견적문의",
        "ai_keywords": ["진공포장", "스탠드형", "대규모", "MAP포장", "PLC제어"],
        "sort_order": 2,
        "images": [
            {"url": "/images/products/bpk-v800-01.jpg", "alt_text": "BPK-V800 정면"},
        ],
    },
    # ── 질소충진포장기 ──
    {
        "id": "prod-n2-001",
        "category_id": "cat-nitrogen",
        "name": "BPK-N300 질소충진포장기",
        "slug": "bpk-n300-nitrogen-filler",
        "subtitle": "과자·스낵류 질소충진 전용 포장기",
        "description": (
            "BPK-N300은 과자, 스낵, 건조식품 등의 질소충진 포장에 특화된 장비입니다. "
            "질소가스를 정밀 제어하여 제품의 산화를 방지하고 유통기한을 연장합니다. "
            "연속 작업이 가능한 로터리 방식으로 시간당 1,200팩 이상 생산 가능합니다."
        ),
        "thumbnail_url": "/images/products/bpk-n300-thumb.jpg",
        "status": ProductStatus.ACTIVE,
        "specs": {
            "모델명": "BPK-N300",
            "포장방식": "로터리 질소충진",
            "생산능력": "1,200팩/시간",
            "봉투폭": "100~300mm",
            "충진량": "50~500g",
            "전원": "삼상 380V / 60Hz",
            "소비전력": "2.5kW",
            "외형치수": "1200 x 900 x 1800mm",
            "중량": "450kg",
        },
        "price": 15000000,
        "price_label": "견적문의",
        "ai_keywords": ["질소충진", "스낵포장", "과자포장", "MAP", "로터리"],
        "sort_order": 1,
        "images": [
            {"url": "/images/products/bpk-n300-01.jpg", "alt_text": "BPK-N300 전체"},
        ],
    },
    {
        "id": "prod-n2-002",
        "category_id": "cat-nitrogen",
        "name": "BPK-N500 자동 질소충진라인",
        "slug": "bpk-n500-auto-nitrogen-line",
        "subtitle": "대량생산을 위한 자동화 질소충진 포장 시스템",
        "description": (
            "BPK-N500은 대량 생산라인에 통합 가능한 자동 질소충진 시스템입니다. "
            "자동 급대, 계량, 충진, 질소치환, 실링, 날인까지 원스톱 처리하며 "
            "터치스크린 HMI로 전체 공정을 모니터링합니다."
        ),
        "thumbnail_url": "/images/products/bpk-n500-thumb.jpg",
        "status": ProductStatus.ACTIVE,
        "specs": {
            "모델명": "BPK-N500",
            "포장방식": "연속 자동 질소충진",
            "생산능력": "2,400팩/시간",
            "봉투폭": "150~500mm",
            "충진량": "100~2000g",
            "전원": "삼상 380V / 60Hz",
            "소비전력": "5.0kW",
            "외형치수": "4500 x 1200 x 2000mm",
            "중량": "1,200kg",
        },
        "price": 45000000,
        "price_label": "견적문의",
        "ai_keywords": ["질소충진", "자동화", "대량생산", "포장라인", "HMI"],
        "sort_order": 2,
        "images": [
            {"url": "/images/products/bpk-n500-01.jpg", "alt_text": "BPK-N500 라인 전경"},
        ],
    },
    # ── 실링기/밴드실러 ──
    {
        "id": "prod-seal-001",
        "category_id": "cat-sealer",
        "name": "BPK-BS200 연속 밴드실러",
        "slug": "bpk-bs200-band-sealer",
        "subtitle": "연속 작업이 가능한 수직/수평형 밴드실러",
        "description": (
            "BPK-BS200은 연속 실링이 가능한 밴드실러입니다. "
            "수직·수평 겸용으로 다양한 파우치 및 봉투를 빠르게 밀봉합니다. "
            "온도 디지털 제어로 실링 품질이 일정하며, 날인 기능으로 "
            "유통기한·LOT 번호를 동시에 인쇄할 수 있습니다."
        ),
        "thumbnail_url": "/images/products/bpk-bs200-thumb.jpg",
        "status": ProductStatus.ACTIVE,
        "specs": {
            "모델명": "BPK-BS200",
            "실링방식": "연속 밴드 열접착",
            "실링폭": "12mm",
            "실링속도": "0~12m/min (조절)",
            "적용봉투": "PE, PP, 나일론, 알루미늄 복합필름",
            "전원": "단상 220V / 60Hz",
            "소비전력": "0.6kW",
            "외형치수": "400 x 370 x 780mm",
            "중량": "32kg",
        },
        "price": 1200000,
        "price_label": "견적문의",
        "ai_keywords": ["밴드실러", "실링기", "열접착", "날인", "연속실링"],
        "sort_order": 1,
        "images": [
            {"url": "/images/products/bpk-bs200-01.jpg", "alt_text": "BPK-BS200 밴드실러"},
        ],
    },
    {
        "id": "prod-seal-002",
        "category_id": "cat-sealer",
        "name": "BPK-TS400 트레이 실러",
        "slug": "bpk-ts400-tray-sealer",
        "subtitle": "도시락·반찬 트레이 자동 실링기",
        "description": (
            "BPK-TS400은 도시락, 반찬, HMR 트레이의 자동 실링에 특화된 장비입니다. "
            "MAP(가스치환) 옵션으로 신선도를 극대화하며, "
            "금형 교체로 다양한 트레이 규격에 대응합니다."
        ),
        "thumbnail_url": "/images/products/bpk-ts400-thumb.jpg",
        "status": ProductStatus.ACTIVE,
        "specs": {
            "모델명": "BPK-TS400",
            "실링방식": "트레이 상부 필름 열접착",
            "트레이 규격": "최대 227 x 178mm (금형 교체)",
            "생산능력": "6~10트레이/분",
            "전원": "삼상 380V / 60Hz",
            "소비전력": "3.0kW",
            "외형치수": "1300 x 750 x 1500mm",
            "중량": "350kg",
            "옵션": "MAP 가스치환, 자동 적재",
        },
        "price": 22000000,
        "price_label": "견적문의",
        "ai_keywords": ["트레이실러", "도시락포장", "HMR", "MAP", "반찬포장"],
        "sort_order": 2,
        "images": [
            {"url": "/images/products/bpk-ts400-01.jpg", "alt_text": "BPK-TS400 트레이실러"},
        ],
    },
    # ── 라벨러/인쇄기 ──
    {
        "id": "prod-label-001",
        "category_id": "cat-labeler",
        "name": "BPK-AL100 자동 라벨러",
        "slug": "bpk-al100-auto-labeler",
        "subtitle": "원형·사각 용기 자동 라벨 부착기",
        "description": (
            "BPK-AL100은 원형·사각 용기에 라벨을 자동으로 부착하는 장비입니다. "
            "센서 감지로 정확한 위치에 라벨을 부착하며, "
            "생산라인 인라인 연결이 가능합니다."
        ),
        "thumbnail_url": "/images/products/bpk-al100-thumb.jpg",
        "status": ProductStatus.ACTIVE,
        "specs": {
            "모델명": "BPK-AL100",
            "부착방식": "자동 센서 감지",
            "부착속도": "20~60개/분",
            "라벨 폭": "20~120mm",
            "적용 용기": "원형, 사각, 타원형",
            "전원": "단상 220V / 60Hz",
            "소비전력": "0.3kW",
        },
        "price": 5500000,
        "price_label": "견적문의",
        "ai_keywords": ["라벨러", "라벨부착기", "자동라벨", "인라인"],
        "sort_order": 1,
        "images": [
            {"url": "/images/products/bpk-al100-01.jpg", "alt_text": "BPK-AL100 라벨러"},
        ],
    },
    # ── 계량/충전기 ──
    {
        "id": "prod-weigh-001",
        "category_id": "cat-weigher",
        "name": "BPK-CW10 조합 계량기",
        "slug": "bpk-cw10-combination-weigher",
        "subtitle": "10헤드 조합 계량기 — 고속 정밀 계량",
        "description": (
            "BPK-CW10은 10헤드 조합 계량 방식으로 다양한 식품을 고속·정밀 계량합니다. "
            "과자, 견과류, 건어물, 냉동식품 등 입상·과립형 식품에 최적이며 "
            "포장기와 연동하여 완전 자동화 라인을 구성할 수 있습니다."
        ),
        "thumbnail_url": "/images/products/bpk-cw10-thumb.jpg",
        "status": ProductStatus.ACTIVE,
        "specs": {
            "모델명": "BPK-CW10",
            "계량방식": "10헤드 조합 계량",
            "계량범위": "10~1,000g",
            "계량정도": "±0.5~1.0g",
            "계량속도": "70회/분",
            "전원": "단상 220V / 60Hz",
            "소비전력": "0.8kW",
            "외형치수": "Ø1100 x 1500mm",
            "중량": "280kg",
        },
        "price": 28000000,
        "price_label": "견적문의",
        "ai_keywords": ["계량기", "조합계량", "정밀계량", "자동계량", "멀티헤드"],
        "sort_order": 1,
        "images": [
            {"url": "/images/products/bpk-cw10-01.jpg", "alt_text": "BPK-CW10 계량기"},
        ],
    },
    {
        "id": "prod-weigh-002",
        "category_id": "cat-weigher",
        "name": "BPK-LF200 액상 충전기",
        "slug": "bpk-lf200-liquid-filler",
        "subtitle": "음료·소스류 정량 액상 충전기",
        "description": (
            "BPK-LF200은 음료, 소스, 드레싱 등 액상 제품의 정량 충전에 "
            "특화된 장비입니다. 서보모터 구동 피스톤 방식으로 "
            "오차 ±1% 이내의 정밀 충전이 가능합니다."
        ),
        "thumbnail_url": "/images/products/bpk-lf200-thumb.jpg",
        "status": ProductStatus.ACTIVE,
        "specs": {
            "모델명": "BPK-LF200",
            "충전방식": "서보 피스톤",
            "충전범위": "50~2,000ml",
            "충전정도": "±1%",
            "충전속도": "20~40병/분",
            "전원": "삼상 380V / 60Hz",
            "소비전력": "2.0kW",
        },
        "price": 18000000,
        "price_label": "견적문의",
        "ai_keywords": ["액상충전", "충전기", "음료충전", "소스충전", "서보"],
        "sort_order": 2,
        "images": [
            {"url": "/images/products/bpk-lf200-01.jpg", "alt_text": "BPK-LF200 충전기"},
        ],
    },
    # ── 컨베이어/이송장비 ──
    {
        "id": "prod-conv-001",
        "category_id": "cat-conveyor",
        "name": "BPK-BC300 벨트 컨베이어",
        "slug": "bpk-bc300-belt-conveyor",
        "subtitle": "식품공장 라인 연결용 스테인리스 벨트 컨베이어",
        "description": (
            "BPK-BC300은 식품공장 HACCP 기준에 맞춘 스테인리스 벨트 컨베이어입니다. "
            "속도 조절, 높이 조절이 가능하며 세척이 용이한 구조입니다. "
            "표준 길이 3m이며 맞춤 제작이 가능합니다."
        ),
        "thumbnail_url": "/images/products/bpk-bc300-thumb.jpg",
        "status": ProductStatus.ACTIVE,
        "specs": {
            "모델명": "BPK-BC300",
            "벨트 폭": "300mm (400, 500mm 옵션)",
            "컨베이어 길이": "3,000mm (맞춤 가능)",
            "속도": "0~20m/min (인버터)",
            "재질": "STS 304 프레임 + 식품용 PU벨트",
            "전원": "단상 220V / 60Hz",
            "소비전력": "0.4kW",
        },
        "price": 3200000,
        "price_label": "견적문의",
        "ai_keywords": ["컨베이어", "벨트컨베이어", "이송장비", "HACCP", "생산라인"],
        "sort_order": 1,
        "images": [
            {"url": "/images/products/bpk-bc300-01.jpg", "alt_text": "BPK-BC300 컨베이어"},
        ],
    },
]


HACCP_INSTITUTIONS = [
    {
        "id": "haccp-001",
        "name": "한국식품안전관리인증원",
        "address": "충청북도 청주시 흥덕구 오송읍 오송생명2로 187",
        "phone": "043-240-1000",
        "fax": "043-240-1010",
        "email": "info@haccp.or.kr",
        "website": "https://www.haccp.or.kr",
        "region": "충청북도",
        "category": "정부기관",
        "description": "HACCP 인증 총괄 기관. 식품 및 축산물 HACCP 인증 심사·관리를 담당하는 식품의약품안전처 산하 전문기관.",
    },
    {
        "id": "haccp-002",
        "name": "한국능률협회인증원 (KMA)",
        "address": "서울특별시 영등포구 의사당대로 22",
        "phone": "02-3786-0114",
        "fax": "02-3786-0200",
        "email": "kmar@kmar.co.kr",
        "website": "https://www.kmar.co.kr",
        "region": "서울특별시",
        "category": "민간인증기관",
        "description": "ISO, HACCP 등 다양한 경영시스템 인증을 제공하는 민간 인증기관. 식품제조·가공업 HACCP 인증 심사 수행.",
    },
    {
        "id": "haccp-003",
        "name": "한국품질재단 (KFQ)",
        "address": "서울특별시 금천구 가산디지털2로 70",
        "phone": "02-2025-9000",
        "fax": "02-2025-9100",
        "email": "haccp@kfq.or.kr",
        "website": "https://www.kfq.or.kr",
        "region": "서울특별시",
        "category": "민간인증기관",
        "description": "품질경영 및 식품안전 인증 전문기관. HACCP, ISO 22000, FSSC 22000 인증 심사 서비스 제공.",
    },
    {
        "id": "haccp-004",
        "name": "한국식품산업협회",
        "address": "서울특별시 영등포구 당산로 41길 11",
        "phone": "02-6393-9000",
        "fax": "02-6393-9090",
        "email": "kfia@kfia.or.kr",
        "website": "https://www.kfia.or.kr",
        "region": "서울특별시",
        "category": "업종단체",
        "description": "식품산업 발전을 위한 업종단체. 식품제조업체 대상 HACCP 컨설팅 및 교육 프로그램 운영.",
    },
    {
        "id": "haccp-005",
        "name": "한국표준협회 (KSA)",
        "address": "서울특별시 강남구 테헤란로 69길 5",
        "phone": "02-6009-4500",
        "fax": "02-6009-4600",
        "email": "ksa@ksa.or.kr",
        "website": "https://www.ksa.or.kr",
        "region": "서울특별시",
        "category": "민간인증기관",
        "description": "한국 표준 및 품질경영 전문기관. HACCP, KS 인증 등 식품안전 관련 인증 서비스 제공.",
    },
    {
        "id": "haccp-006",
        "name": "한국컨설팅협회 HACCP센터",
        "address": "서울특별시 서초구 강남대로 309",
        "phone": "02-3476-6161",
        "fax": "02-3476-6262",
        "email": "haccp@consulting.or.kr",
        "website": "https://www.consulting.or.kr",
        "region": "서울특별시",
        "category": "컨설팅",
        "description": "중소 식품제조업체 대상 HACCP 인증 컨설팅 전문. 선행요건 구축부터 인증 심사 대비까지 원스톱 지원.",
    },
    {
        "id": "haccp-007",
        "name": "부산광역시 HACCP지원센터",
        "address": "부산광역시 사상구 학감대로 252",
        "phone": "051-310-5500",
        "fax": "051-310-5599",
        "email": "haccp@busan.go.kr",
        "website": "https://www.busan.go.kr",
        "region": "부산광역시",
        "category": "지자체지원",
        "description": "부산 소재 식품업체 HACCP 인증 지원. 인증비용 보조, 시설개선 컨설팅, 사후관리 지원.",
    },
    {
        "id": "haccp-008",
        "name": "경기도 식품안전센터",
        "address": "경기도 수원시 장안구 수성로 209",
        "phone": "031-8008-4100",
        "fax": "031-8008-4199",
        "email": "food@gg.go.kr",
        "website": "https://www.gg.go.kr",
        "region": "경기도",
        "category": "지자체지원",
        "description": "경기도 식품제조업체 대상 HACCP 인증 지원 및 식품안전 관리. 무료 컨설팅 및 교육 프로그램 운영.",
    },
    {
        "id": "haccp-009",
        "name": "대한상공회의소 식품인증팀",
        "address": "서울특별시 중구 세종대로 39",
        "phone": "02-6050-3114",
        "fax": "02-6050-3200",
        "email": "food@korcham.net",
        "website": "https://www.korcham.net",
        "region": "서울특별시",
        "category": "업종단체",
        "description": "중소기업 HACCP 인증 지원 사업. 인증 컨설팅비 지원 및 사후관리 교육 프로그램 운영.",
    },
    {
        "id": "haccp-010",
        "name": "전라남도 농식품HACCP센터",
        "address": "전라남도 나주시 빛가람로 601",
        "phone": "061-286-7700",
        "fax": "061-286-7799",
        "email": "haccp@jeonnam.go.kr",
        "website": "https://www.jeonnam.go.kr",
        "region": "전라남도",
        "category": "지자체지원",
        "description": "전남 지역 농식품 제조업체 대상 HACCP 인증 지원. 농산물 가공시설 HACCP 컨설팅 제공.",
    },
    {
        "id": "haccp-011",
        "name": "세계인증기술원 (GLCT)",
        "address": "서울특별시 구로구 디지털로 272",
        "phone": "02-2107-1100",
        "fax": "02-2107-1199",
        "email": "info@glct.co.kr",
        "website": "https://www.glct.co.kr",
        "region": "서울특별시",
        "category": "민간인증기관",
        "description": "글로벌 식품안전 인증 전문. HACCP, ISO 22000, FSSC 22000, BRC 등 국제 식품안전 인증 심사 수행.",
    },
    {
        "id": "haccp-012",
        "name": "대구경북 식품산업지원센터",
        "address": "대구광역시 달서구 성서공단로 11길 62",
        "phone": "053-580-7800",
        "fax": "053-580-7899",
        "email": "food@dgfez.go.kr",
        "website": "https://www.dgfez.go.kr",
        "region": "대구광역시",
        "category": "지자체지원",
        "description": "대구·경북 소재 식품제조업체의 HACCP 인증 취득을 지원. 시설 개보수 자금 지원 및 전문가 파견.",
    },
]


async def seed():
    """Insert seed data into the database."""
    await init_db()

    async with async_session_factory() as session:
        # ── Admin user (if not exists) ───────────────────────────────────
        existing_admin = await session.execute(
            select(User).where(User.email == ADMIN_USER["email"])
        )
        if not existing_admin.scalar_one_or_none():
            admin = User(
                id=ADMIN_USER["id"],
                email=ADMIN_USER["email"],
                password_hash=hash_password("Admin1234!"),
                name=ADMIN_USER["name"],
                role=ADMIN_USER["role"],
                status=ADMIN_USER["status"],
                email_verified=ADMIN_USER["email_verified"],
            )
            session.add(admin)
            logger.info("✅ Admin user created: %s", admin.email)
        else:
            logger.info("⏭️  Admin user already exists")

        # ── Categories ───────────────────────────────────────────────────
        for cat_data in CATEGORIES:
            existing = await session.execute(
                select(Category).where(Category.id == cat_data["id"])
            )
            if not existing.scalar_one_or_none():
                cat = Category(**cat_data)
                session.add(cat)
                logger.info("✅ Category: %s", cat_data["name"])
            else:
                logger.info("⏭️  Category exists: %s", cat_data["name"])

        await session.flush()

        # ── Products ─────────────────────────────────────────────────────
        for prod_data in PRODUCTS:
            existing = await session.execute(
                select(Product).where(Product.id == prod_data["id"])
            )
            if existing.scalar_one_or_none():
                logger.info("⏭️  Product exists: %s", prod_data["name"])
                continue

            images_data = prod_data.pop("images", [])
            product = Product(
                **prod_data,
                author_id=ADMIN_USER["id"],
            )
            session.add(product)
            await session.flush()

            for idx, img in enumerate(images_data):
                pi = ProductImage(
                    product_id=product.id,
                    url=img["url"],
                    alt_text=img.get("alt_text"),
                    sort_order=idx,
                )
                session.add(pi)

            # Restore images for idempotency
            prod_data["images"] = images_data
            logger.info("✅ Product: %s", prod_data["name"])

        # ── HACCP Institutions ───────────────────────────────────────────
        for inst_data in HACCP_INSTITUTIONS:
            existing = await session.execute(
                select(HaccpInstitution).where(HaccpInstitution.id == inst_data["id"])
            )
            if not existing.scalar_one_or_none():
                institution = HaccpInstitution(**inst_data)
                session.add(institution)
                logger.info("✅ HACCP Institution: %s", inst_data["name"])
            else:
                logger.info("⏭️  HACCP Institution exists: %s", inst_data["name"])

        await session.commit()
        logger.info("🎉 Seed complete!")


if __name__ == "__main__":
    asyncio.run(seed())
