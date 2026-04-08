"""
BPK Hub — APScheduler Setup
Background tasks: announcement collection, market price updates, etc.
"""
import logging

from apscheduler.schedulers.asyncio import AsyncIOScheduler

from app.services.announcement_crawler import run_collection

logger = logging.getLogger("bpk.scheduler")

scheduler = AsyncIOScheduler()


async def collect_announcements():
    """Collect government announcements from 기업마당 API."""
    logger.info("Scheduler: starting announcement collection")
    try:
        stats = await run_collection(max_pages=3, page_size=50)
        logger.info(
            "Scheduler: announcement collection complete — inserted=%d, skipped=%d, updated=%d, errors=%d",
            stats["inserted"],
            stats["skipped"],
            stats["updated"],
            stats["errors"],
        )
    except Exception as e:
        logger.error("Scheduler: announcement collection failed: %s", e, exc_info=True)


async def update_market_prices():
    """Stub: Update market prices from KAMIS API."""
    logger.info("Scheduler: updating market prices (stub)")


def setup_scheduler():
    """Initialize scheduled jobs."""
    # Announcement collection: every day at 06:00 KST (21:00 UTC previous day)
    scheduler.add_job(
        collect_announcements,
        "cron",
        hour=6,
        minute=0,
        id="collect_announcements",
        replace_existing=True,
    )

    # Market price updates: every day at 10:00 KST
    scheduler.add_job(
        update_market_prices,
        "cron",
        hour=10,
        minute=0,
        id="update_market_prices",
        replace_existing=True,
    )

    logger.info("Scheduler configured with %d jobs", len(scheduler.get_jobs()))
    return scheduler
