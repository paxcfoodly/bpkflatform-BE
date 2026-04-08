"""
BPK Hub — 기업마당 지원사업 공고 수집기
Fetches government support program announcements from the Bizinfo API,
parses the JSON, and upserts into the announcements table (dedup by source_url).
"""
import logging
from datetime import datetime, timezone
from typing import Any

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import async_session_factory
from app.models.enums import AnnouncementStatus
from app.models.models import Announcement

logger = logging.getLogger("bpk.crawler.announcement")
settings = get_settings()

BASE_URL = "https://www.bizinfo.go.kr"

# 기업마당 API 분야(category) codes
CATEGORIES = ["금융", "기술", "인력", "수출", "내수", "창업", "경영", "기타"]


def _norm(value: Any) -> str:
    """Normalise a possibly-None value to a stripped string."""
    return (str(value) if value is not None else "").strip()


def _parse_date(date_str: str | None) -> datetime | None:
    """Parse common Korean date formats (YYYYMMDD, YYYY-MM-DD, etc.) into a timezone-aware datetime."""
    if not date_str:
        return None
    cleaned = date_str.strip().replace(".", "-").replace("/", "-")
    # Remove any non-date characters
    for fmt in ("%Y-%m-%d", "%Y%m%d", "%Y-%m-%d %H:%M:%S"):
        try:
            dt = datetime.strptime(cleaned[:len("2006-01-02 15:04:05")], fmt)
            return dt.replace(tzinfo=timezone.utc)
        except (ValueError, IndexError):
            continue
    return None


def _determine_status(start_date: datetime | None, end_date: datetime | None) -> AnnouncementStatus:
    """Determine announcement status based on dates."""
    now = datetime.now(timezone.utc)
    if end_date and end_date < now:
        return AnnouncementStatus.CLOSED
    if start_date and start_date > now:
        return AnnouncementStatus.UPCOMING
    return AnnouncementStatus.OPEN


def _build_source_url(item: dict) -> str:
    """Construct the full source URL for an announcement item."""
    link = item.get("link") or item.get("pblancUrl") or ""
    if link.startswith("/"):
        link = f"{BASE_URL}{link}"
    elif not link.startswith("http"):
        # Build URL from pblancId if available
        pblanc_id = item.get("pblancId") or item.get("seq")
        if pblanc_id:
            link = f"{BASE_URL}/web/lay1/bbs/S1T122C128/AS/74/view.do?pblancId={pblanc_id}"
        else:
            link = f"{BASE_URL}/web/lay1/bbs/S1T122C128/AS/74/list.do"
    return link


async def fetch_announcements_from_api(
    page: int = 1,
    page_size: int = 50,
) -> list[dict]:
    """
    Fetch announcement items from the 기업마당 API.
    Returns parsed list of announcement dictionaries.
    """
    api_key = settings.BIZINFO_API_KEY
    if not api_key:
        logger.error("BIZINFO_API_KEY is not configured")
        return []

    params = {
        "crtfcKey": api_key,
        "dataType": "json",
        "pageIndex": str(page),
        "pageUnit": str(page_size),
    }

    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.get(settings.BIZINFO_API_URL, params=params)
            response.raise_for_status()
            data = response.json()

        # The API returns data under "jsonArray" key
        if isinstance(data, dict) and "jsonArray" in data:
            data = data["jsonArray"]

        items = []
        if isinstance(data, dict):
            items = data.get("item", [])
            if isinstance(items, dict):
                items = [items]
        elif isinstance(data, list):
            items = data

        logger.info(
            "Fetched %d announcement items from 기업마당 API (page=%d)",
            len(items),
            page,
        )
        return items

    except httpx.HTTPStatusError as e:
        logger.error("기업마당 API HTTP error: %s (status=%d)", e, e.response.status_code)
        return []
    except httpx.RequestError as e:
        logger.error("기업마당 API request error: %s", e)
        return []
    except Exception as e:
        logger.error("기업마당 API unexpected error: %s", e, exc_info=True)
        return []


def parse_announcement_item(item: dict) -> dict:
    """Parse a raw API item into a dict matching the Announcement model."""
    title = _norm(item.get("title")) or _norm(item.get("pblancNm"))
    source_url = _build_source_url(item)
    organization = (
        _norm(item.get("author"))
        or _norm(item.get("jrsdInsttNm"))
        or _norm(item.get("excInsttNm"))
        or "기업마당"
    )
    category = (
        _norm(item.get("lcategory"))
        or _norm(item.get("pldirSportRealmLclasCodeNm"))
        or None
    )
    content = (
        _norm(item.get("description"))
        or _norm(item.get("bsnsSumryCn"))
        or None
    )

    # Parse dates
    # reqstBeginEndDe = "2026-04-01~2026-05-01"
    period = _norm(item.get("reqstDt")) or _norm(item.get("reqstBeginEndDe"))
    start_date = None
    end_date = None
    if period and "~" in period:
        parts = period.split("~")
        start_date = _parse_date(parts[0])
        end_date = _parse_date(parts[1]) if len(parts) > 1 else None
    else:
        start_date = _parse_date(period) if period else None
        end_date = _parse_date(item.get("endDt"))

    # Fallback: try pubDate as start_date
    if not start_date:
        start_date = _parse_date(
            item.get("pubDate") or item.get("creatPnttm")
        )

    status = _determine_status(start_date, end_date)

    return {
        "title": title,
        "source_url": source_url,
        "organization": organization,
        "category": category,
        "content": content,
        "status": status,
        "start_date": start_date,
        "end_date": end_date,
        "raw_data": item,
    }


async def save_announcements(db: AsyncSession, parsed_items: list[dict]) -> dict:
    """
    Save parsed announcements to DB, deduplicating by source_url.
    Returns counts: {"inserted": int, "skipped": int, "updated": int}.
    """
    inserted = 0
    skipped = 0
    updated = 0

    for item_data in parsed_items:
        source_url = item_data["source_url"]
        if not source_url or not item_data["title"]:
            skipped += 1
            continue

        # Check for existing by source_url
        result = await db.execute(
            select(Announcement).where(Announcement.source_url == source_url)
        )
        existing = result.scalar_one_or_none()

        if existing:
            # Update status if needed (e.g., OPEN → CLOSED)
            new_status = item_data["status"]
            if existing.status != new_status:
                existing.status = new_status
                existing.updated_at = datetime.now(timezone.utc)
                updated += 1
            else:
                skipped += 1
        else:
            announcement = Announcement(
                title=item_data["title"],
                source_url=source_url,
                organization=item_data["organization"],
                category=item_data["category"],
                content=item_data["content"],
                status=item_data["status"],
                start_date=item_data["start_date"],
                end_date=item_data["end_date"],
                raw_data=item_data["raw_data"],
                collected_at=datetime.now(timezone.utc),
            )
            db.add(announcement)
            inserted += 1

    await db.commit()
    return {"inserted": inserted, "skipped": skipped, "updated": updated}


async def run_collection(max_pages: int = 3, page_size: int = 50) -> dict:
    """
    Full collection run: fetch from API, parse, and save to DB.
    Called by the scheduler or manually for testing.
    """
    logger.info("Starting announcement collection (max_pages=%d, page_size=%d)", max_pages, page_size)
    total_stats = {"inserted": 0, "skipped": 0, "updated": 0, "errors": 0}

    async with async_session_factory() as db:
        for page in range(1, max_pages + 1):
            try:
                raw_items = await fetch_announcements_from_api(page=page, page_size=page_size)
                if not raw_items:
                    logger.info("No more items at page %d, stopping", page)
                    break

                parsed = [parse_announcement_item(item) for item in raw_items]
                stats = await save_announcements(db, parsed)

                total_stats["inserted"] += stats["inserted"]
                total_stats["skipped"] += stats["skipped"]
                total_stats["updated"] += stats["updated"]

                logger.info(
                    "Page %d: inserted=%d, skipped=%d, updated=%d",
                    page,
                    stats["inserted"],
                    stats["skipped"],
                    stats["updated"],
                )

                # If we got fewer items than page_size, we've reached the end
                if len(raw_items) < page_size:
                    break

            except Exception as e:
                logger.error("Error processing page %d: %s", page, e, exc_info=True)
                total_stats["errors"] += 1

    logger.info(
        "Collection complete: inserted=%d, skipped=%d, updated=%d, errors=%d",
        total_stats["inserted"],
        total_stats["skipped"],
        total_stats["updated"],
        total_stats["errors"],
    )
    return total_stats
