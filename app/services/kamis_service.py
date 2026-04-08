"""
BPK Hub — KAMIS (농산물유통정보) API Integration Service

Fetches commodity price data from the KAMIS Open API, caches in memory (TTL 5min),
and provides current prices + historical trends for 8 food-industry commodities.
Falls back to last successful data when the upstream API is unavailable.
"""
import json
import logging
import ssl
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from typing import Any

import httpx

from app.core.config import get_settings
from app.core.cache import cache_get, cache_set, fallback_get, fallback_set

logger = logging.getLogger("bpk.kamis")
settings = get_settings()


def _kamis_ssl_context() -> ssl.SSLContext:
    """Create an SSL context compatible with KAMIS's legacy TLS configuration."""
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    ctx.set_ciphers("DEFAULT:@SECLEVEL=1")
    return ctx

# ── KAMIS item code mapping ────────────────────────────────────────────────────
# Map our CommodityType enum values to KAMIS (item_category_code, item_code, kind_code, product_rank_code)
# KAMIS codes reference: 품목코드표 (부류코드 + 품목코드 + 품종코드 + 등급코드)
# 100=식량작물, 200=채소류, 300=특용작물, 400=과일류, 500=축산물, 600=수산물
KAMIS_ITEM_MAP: dict[str, dict[str, str]] = {
    "WHEAT_FLOUR": {
        # KAMIS does not track 밀가루 (processed food) — no API data available.
        # Kept for schema compatibility; will return null prices.
        "item_category_code": "",
        "item_code": "",
        "kind_code": "",
        "product_rank_code": "",
        "unit": "kg",
        "label": "밀가루",
        "unavailable": True,
    },
    "SUGAR": {
        # KAMIS does not track 설탕 (processed food) — no API data available.
        "item_category_code": "",
        "item_code": "",
        "kind_code": "",
        "product_rank_code": "",
        "unit": "kg",
        "label": "설탕",
        "unavailable": True,
    },
    "SOYBEAN_OIL": {
        # KAMIS does not track 식용유 (processed food) — no API data available.
        "item_category_code": "",
        "item_code": "",
        "kind_code": "",
        "product_rank_code": "",
        "unit": "L",
        "label": "식용유",
        "unavailable": True,
    },
    "RICE": {
        "item_category_code": "100",  # 식량작물
        "item_code": "111",           # 쌀
        "kind_code": "01",            # 일반계 20kg
        "product_rank_code": "04",    # 상품
        "unit": "20kg",
        "label": "쌀",
    },
    "MILK": {
        "item_category_code": "500",  # 축산물
        "item_code": "9908",          # 우유 — 흰우유
        "kind_code": "01",
        "product_rank_code": "04",
        "unit": "1L",
        "label": "우유",
    },
    "EGG": {
        "item_category_code": "500",
        "item_code": "9903",          # 계란 — 특란 30구
        "kind_code": "23",
        "product_rank_code": "04",
        "unit": "30구",
        "label": "달걀",
    },
    "PORK": {
        "item_category_code": "500",
        "item_code": "4304",          # 돼지고기 — 삼겹살
        "kind_code": "27",
        "product_rank_code": "04",
        "unit": "100g",
        "label": "돼지고기(삼겹살)",
    },
    "CHICKEN": {
        "item_category_code": "500",
        "item_code": "9901",          # 닭 — 육계(kg)
        "kind_code": "99",
        "product_rank_code": "04",
        "unit": "1kg",
        "label": "닭고기",
    },
}

CACHE_TTL = 1800  # 30 minutes
CACHE_PREFIX = "kamis:"
FALLBACK_PREFIX = "kamis_fallback:"


def _parse_price(raw: str | None) -> Decimal | None:
    """Parse a price string like '53,800' or '-' into Decimal."""
    if not raw or raw.strip() in ("-", "", "0"):
        return None
    try:
        cleaned = raw.strip().replace(",", "")
        return Decimal(cleaned)
    except (InvalidOperation, ValueError):
        return None


def _parse_float(raw: str | None) -> float | None:
    """Parse a float string like '2.50' or '-' into float."""
    if not raw or raw.strip() in ("-", ""):
        return None
    try:
        return float(raw.strip().replace(",", ""))
    except (ValueError, TypeError):
        return None


async def _fetch_kamis_daily_prices() -> list[dict[str, Any]]:
    """
    Fetch daily retail prices for all 8 commodities from KAMIS API.
    Uses the '일일가격정보' endpoint (action=dailyPriceByCategoryList).
    Items marked unavailable (processed foods not tracked by KAMIS) get null prices.
    """
    results: list[dict[str, Any]] = []
    today = date.today().strftime("%Y-%m-%d")

    # Separate available vs unavailable items
    available_items: dict[str, list[tuple[str, dict]]] = {}  # category_code → items
    for commodity_key, info in KAMIS_ITEM_MAP.items():
        if info.get("unavailable"):
            # Add placeholder for items KAMIS doesn't track
            results.append({
                "commodity": commodity_key,
                "label": info["label"],
                "unit": info["unit"],
                "price": None,
                "prev_price": None,
                "week_price": None,
                "month_price": None,
                "year_price": None,
                "change_amount": None,
                "change_rate": None,
                "direction": "stable",
                "comparison_basis": None,
                "date": today,
                "unavailable": True,
            })
            continue
        cat = info["item_category_code"]
        available_items.setdefault(cat, []).append((commodity_key, info))

    async with httpx.AsyncClient(timeout=15.0, follow_redirects=True, verify=_kamis_ssl_context()) as client:
        for category_code, items in available_items.items():
            try:
                params = {
                    "action": "dailyPriceByCategoryList",
                    "p_cert_key": settings.KAMIS_CERT_KEY,
                    "p_cert_id": settings.KAMIS_CERT_ID,
                    "p_returntype": "json",
                    "p_product_cls_code": "01",  # 소매
                    "p_item_category_code": category_code,
                    "p_country_code": "1101",   # 서울
                    "p_regday": today,
                    "p_convert_kg_yn": "N",
                }

                resp = await client.get(settings.KAMIS_API_URL, params=params)
                resp.raise_for_status()
                data = resp.json()

                price_list = _extract_price_list(data)
                if not price_list:
                    logger.warning("KAMIS returned no price data for category %s", category_code)
                    continue

                for commodity_key, info in items:
                    matched = _match_item(price_list, info)
                    if matched:
                        raw_today = _parse_price(matched.get("dpr1"))      # 당일
                        raw_prev = _parse_price(matched.get("dpr2"))       # 1일전
                        week_price = _parse_price(matched.get("dpr3"))     # 1주일전
                        month_price = _parse_price(matched.get("dpr5"))    # 1개월전
                        year_price = _parse_price(matched.get("dpr6"))     # 1년전

                        # Use today's price if available, otherwise yesterday's
                        current_price = raw_today if raw_today else raw_prev
                        # For prev_price comparison: if today has data, prev=yesterday;
                        # if using yesterday's, prev=week price
                        if raw_today:
                            prev_price = raw_prev
                            comparison_basis = "전일 대비"
                        else:
                            prev_price = week_price  # compare to last available
                            comparison_basis = "주간 대비"

                        change_amount = None
                        change_rate = None
                        direction = "stable"

                        if current_price and prev_price:
                            change_amount = round(float(current_price - prev_price), 2)
                            if prev_price > 0:
                                change_rate = round(float((current_price - prev_price) / prev_price * 100), 2)
                            if change_amount > 0:
                                direction = "up"
                            elif change_amount < 0:
                                direction = "down"

                        results.append({
                            "commodity": commodity_key,
                            "label": info["label"],
                            "unit": matched.get("unit", info["unit"]),
                            "price": float(current_price) if current_price else None,
                            "prev_price": float(prev_price) if prev_price else None,
                            "week_price": float(week_price) if week_price else None,
                            "month_price": float(month_price) if month_price else None,
                            "year_price": float(year_price) if year_price else None,
                            "change_amount": change_amount,
                            "change_rate": change_rate,
                            "direction": direction,
                            "comparison_basis": comparison_basis,
                            "date": today,
                        })
                    else:
                        logger.debug("No match for %s in KAMIS category %s", commodity_key, category_code)

            except httpx.HTTPError as e:
                logger.error("KAMIS API HTTP error for category %s: %s", category_code, e)
            except (json.JSONDecodeError, KeyError) as e:
                logger.error("KAMIS API parse error for category %s: %s", category_code, e)

    available_count = sum(1 for r in results if r.get("price") is not None)
    logger.info("KAMIS daily fetch complete: %d/%d items with prices", available_count, len(KAMIS_ITEM_MAP))
    return results


def _extract_price_list(data: dict) -> list[dict]:
    """Extract the price item list from the nested KAMIS response."""
    try:
        price_data = data.get("data", {})
        if isinstance(price_data, dict):
            items = price_data.get("item", [])
            if isinstance(items, list):
                return items
            elif isinstance(items, dict):
                return [items]
        # Sometimes KAMIS wraps in an array
        if isinstance(price_data, list):
            for entry in price_data:
                if isinstance(entry, dict) and "item" in entry:
                    items = entry["item"]
                    return items if isinstance(items, list) else [items]
    except Exception:
        pass
    return []


def _match_item(price_list: list[dict], info: dict) -> dict | None:
    """Find the matching item in the KAMIS price list by item_code and kind_code."""
    target_item = info["item_code"]
    target_kind = info.get("kind_code", "01")

    for item in price_list:
        item_code = str(item.get("item_code", "")).strip()
        kind_code = str(item.get("kind_code", "")).strip()
        rank_code = str(item.get("rank_code", item.get("product_rank_code", ""))).strip()

        if item_code == target_item:
            if kind_code == target_kind:
                return item
    # Fallback: match just by item_code
    for item in price_list:
        if str(item.get("item_code", "")).strip() == target_item:
            return item
    return None


async def _fetch_kamis_trend(commodity_key: str, period: str = "monthly") -> list[dict]:
    """
    Fetch price trend data for a single commodity.
    period: "daily" (recent 30 days), "weekly" (recent 3 months), "monthly" (recent 12 months)
    """
    info = KAMIS_ITEM_MAP.get(commodity_key)
    if not info or info.get("unavailable"):
        return []

    today = date.today()
    if period == "daily":
        start_date = today - timedelta(days=30)
    elif period == "weekly":
        start_date = today - timedelta(days=90)
    else:  # monthly
        start_date = today - timedelta(days=365)

    try:
        async with httpx.AsyncClient(timeout=15.0, follow_redirects=True, verify=_kamis_ssl_context()) as client:
            params = {
                "action": "periodProductList",
                "p_cert_key": settings.KAMIS_CERT_KEY,
                "p_cert_id": settings.KAMIS_CERT_ID,
                "p_returntype": "json",
                "p_product_cls_code": "01",  # 소매
                "p_item_category_code": info["item_category_code"],
                "p_item_code": info["item_code"],
                "p_kind_code": info.get("kind_code", "01"),
                "p_product_rank_code": info.get("product_rank_code", "04"),
                "p_country_code": "1101",  # 서울
                "p_startday": start_date.strftime("%Y-%m-%d"),
                "p_endday": today.strftime("%Y-%m-%d"),
                "p_convert_kg_yn": "N",
            }

            resp = await client.get(settings.KAMIS_API_URL, params=params)
            resp.raise_for_status()
            data = resp.json()

            items = _extract_price_list(data)
            trend_data = []
            seen_dates = set()
            for item in items:
                # Filter to '평균' county data only (skip per-region duplicates)
                county = item.get("countyname", "")
                if county and county != "평균":
                    continue

                yyyy = item.get("yyyy", "")
                regday = item.get("regday", "")
                price_val = _parse_price(item.get("price") or item.get("dpr1"))
                if not price_val:
                    continue

                # Build full date string: "2026-03/20" → "2026-03-20"
                if yyyy and regday:
                    full_date = f"{yyyy}-{regday.replace('/', '-')}"
                elif regday:
                    full_date = regday.strip()
                else:
                    continue

                # Deduplicate by date
                if full_date in seen_dates:
                    continue
                seen_dates.add(full_date)

                trend_data.append({
                    "date": full_date,
                    "price": float(price_val),
                })

            # Sort by date
            trend_data.sort(key=lambda x: x["date"])

            # Downsample for weekly/monthly views
            if period == "weekly" and len(trend_data) > 13:
                step = max(1, len(trend_data) // 13)
                trend_data = trend_data[::step]
            elif period == "monthly" and len(trend_data) > 12:
                step = max(1, len(trend_data) // 12)
                trend_data = trend_data[::step]

            return trend_data

    except httpx.HTTPError as e:
        logger.error("KAMIS trend API error for %s: %s", commodity_key, e)
    except (json.JSONDecodeError, KeyError) as e:
        logger.error("KAMIS trend parse error for %s: %s", commodity_key, e)
    return []


# ── Public API ─────────────────────────────────────────────────────────────────

async def get_current_prices() -> list[dict[str, Any]]:
    """
    Get current prices for all 8 commodities.
    Uses in-memory cache (5 min TTL) → KAMIS API → fallback to last known data.
    """
    cache_key = f"{CACHE_PREFIX}prices:all"
    fallback_key = f"{FALLBACK_PREFIX}prices:all"

    # 1. Try cache
    cached = cache_get(cache_key)
    if cached:
        logger.debug("Cache hit for prices:all")
        return cached

    # 2. Fetch from KAMIS
    prices = await _fetch_kamis_daily_prices()

    if prices:
        cache_set(cache_key, prices, CACHE_TTL)
        fallback_set(fallback_key, prices)
        logger.info("Cached %d price items (TTL %ds)", len(prices), CACHE_TTL)
        return prices

    # 3. Fallback to last known data
    logger.warning("KAMIS API returned no data, falling back to last known prices")
    fallback = fallback_get(fallback_key)
    if fallback:
        data = [dict(item) for item in fallback]
        for item in data:
            item["stale"] = True
        return data

    # 4. Return empty with placeholder structure
    return _generate_placeholder_prices()


async def get_price_trends(commodity: str, period: str = "monthly") -> dict[str, Any]:
    """
    Get price trend data for a specific commodity.
    period: daily | weekly | monthly
    Returns {commodity, label, unit, period, data: [{date, price}...]}
    """
    commodity = commodity.upper()
    if commodity not in KAMIS_ITEM_MAP:
        return {"error": f"Unknown commodity: {commodity}"}

    info = KAMIS_ITEM_MAP[commodity]
    cache_key = f"{CACHE_PREFIX}trend:{commodity}:{period}"
    fallback_key = f"{FALLBACK_PREFIX}trend:{commodity}:{period}"

    # 1. Try cache
    cached = cache_get(cache_key)
    if cached:
        return cached

    # 2. Fetch from KAMIS
    trend_data = await _fetch_kamis_trend(commodity, period)

    result = {
        "commodity": commodity,
        "label": info["label"],
        "unit": info["unit"],
        "period": period,
        "data": trend_data,
        "stale": False,
    }

    if trend_data:
        cache_set(cache_key, result, CACHE_TTL)
        fallback_set(fallback_key, result)
        return result

    # 3. Fallback
    logger.warning("KAMIS trend returned no data for %s/%s, using fallback", commodity, period)
    fallback = fallback_get(fallback_key)
    if fallback:
        data = dict(fallback)
        data["stale"] = True
        return data

    result["data"] = []
    return result


def _generate_placeholder_prices() -> list[dict[str, Any]]:
    """Generate placeholder data when no real or cached data is available."""
    today = date.today().strftime("%Y-%m-%d")
    return [
        {
            "commodity": key,
            "label": info["label"],
            "unit": info["unit"],
            "price": None,
            "prev_price": None,
            "week_price": None,
            "month_price": None,
            "year_price": None,
            "change_amount": None,
            "change_rate": None,
            "direction": "stable",
            "comparison_basis": None,
            "date": today,
            "stale": True,
        }
        for key, info in KAMIS_ITEM_MAP.items()
    ]
