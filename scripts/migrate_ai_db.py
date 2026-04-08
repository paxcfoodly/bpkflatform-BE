"""
bpk.db(SQLite) → 메인 DB(dev.db / PostgreSQL)로 AI 장비 데이터 마이그레이션.

실행: cd bpkflatform-BE && PYTHONPATH=. .venv/bin/python scripts/migrate_ai_db.py

1. 메인 DB에 ai_equipment, ai_packaging_equipment_map, ai_quotations 테이블 생성
2. bpk.db에서 equipment(537), packaging_equipment_map(27), quotation(121) 읽기
3. 메인 DB에 INSERT
4. content_equipment_map(15)도 ai_content_equipment_map으로 이관 (engine_v3가 코드 내 dict로 관리하므로 참고용)
"""

import sqlite3
import asyncio
import os
import sys

# 프로젝트 루트를 path에 추가
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.core.database import engine, Base
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import sessionmaker
from sqlalchemy import text


AI_DB_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "app", "ai", "db", "bpk.db"
)


async def migrate():
    # 1. 테이블 생성
    async with engine.begin() as conn:
        # 새 테이블만 생성 (기존 테이블은 건드리지 않음)
        await conn.run_sync(Base.metadata.create_all)
    print("✅ 테이블 생성 완료 (ai_equipment, ai_packaging_equipment_map, ai_quotations)")

    # 2. SQLite에서 데이터 읽기
    src = sqlite3.connect(AI_DB_PATH)
    src.row_factory = sqlite3.Row

    equipment_rows = src.execute("SELECT * FROM equipment ORDER BY id").fetchall()
    pkg_map_rows = src.execute("SELECT * FROM packaging_equipment_map ORDER BY id").fetchall()
    quotation_rows = src.execute("SELECT * FROM quotation ORDER BY id").fetchall()
    src.close()

    print(f"📦 읽기 완료: equipment={len(equipment_rows)}, pkg_map={len(pkg_map_rows)}, quotation={len(quotation_rows)}")

    # 3. 메인 DB에 INSERT
    async_session = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with async_session() as session:
        # 기존 데이터 확인 (중복 방지)
        existing = await session.execute(text("SELECT COUNT(*) FROM ai_equipment"))
        count = existing.scalar()
        if count > 0:
            print(f"⚠️  ai_equipment에 이미 {count}건이 있습니다. 스킵합니다.")
            print("   초기화하려면: DELETE FROM ai_equipment; DELETE FROM ai_packaging_equipment_map; DELETE FROM ai_quotations;")
            return

        # equipment
        for row in equipment_rows:
            await session.execute(
                text("""
                    INSERT INTO ai_equipment (id, source, category_major, category_minor, name,
                        price_regular, price_sale, note, volume_range, volume_min_ml, volume_max_ml)
                    VALUES (:id, :source, :category_major, :category_minor, :name,
                        :price_regular, :price_sale, :note, :volume_range, :volume_min_ml, :volume_max_ml)
                """),
                {
                    "id": row["id"],
                    "source": row["source"],
                    "category_major": row["category_major"],
                    "category_minor": row["category_minor"],
                    "name": row["name"],
                    "price_regular": row["price_regular"],
                    "price_sale": row["price_sale"],
                    "note": row["note"],
                    "volume_range": row["volume_range"],
                    "volume_min_ml": row["volume_min_ml"],
                    "volume_max_ml": row["volume_max_ml"],
                },
            )
        print(f"  ✅ ai_equipment: {len(equipment_rows)}건 INSERT")

        # packaging_equipment_map
        for row in pkg_map_rows:
            await session.execute(
                text("""
                    INSERT INTO ai_packaging_equipment_map (id, packaging_type, match_keyword, match_target, priority)
                    VALUES (:id, :packaging_type, :match_keyword, :match_target, :priority)
                """),
                {
                    "id": row["id"],
                    "packaging_type": row["packaging_type"],
                    "match_keyword": row["match_keyword"],
                    "match_target": row["match_target"],
                    "priority": row["priority"],
                },
            )
        print(f"  ✅ ai_packaging_equipment_map: {len(pkg_map_rows)}건 INSERT")

        # quotation
        for row in quotation_rows:
            await session.execute(
                text("""
                    INSERT INTO ai_quotations (id, quote_no, quote_date, client, category,
                        item_detail, product_type, bag_size, amount, note, file_format)
                    VALUES (:id, :quote_no, :quote_date, :client, :category,
                        :item_detail, :product_type, :bag_size, :amount, :note, :file_format)
                """),
                {
                    "id": row["id"],
                    "quote_no": row["quote_no"],
                    "quote_date": row["quote_date"],
                    "client": row["client"],
                    "category": row["category"],
                    "item_detail": row["item_detail"],
                    "product_type": row["product_type"],
                    "bag_size": row["bag_size"],
                    "amount": row["amount"],
                    "note": row["note"],
                    "file_format": row["file_format"],
                },
            )
        print(f"  ✅ ai_quotations: {len(quotation_rows)}건 INSERT")

        await session.commit()

    print("\n🎉 마이그레이션 완료!")
    print(f"   ai_equipment: {len(equipment_rows)}건")
    print(f"   ai_packaging_equipment_map: {len(pkg_map_rows)}건")
    print(f"   ai_quotations: {len(quotation_rows)}건")


if __name__ == "__main__":
    asyncio.run(migrate())
