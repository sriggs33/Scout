"""
APScheduler job that runs a full FBref refresh every 2 months.
Scheduled as a cron job on the 1st of every other month at 03:00.
"""

import logging
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

from app.scrapers.fbref import FBrefScraper

logger = logging.getLogger(__name__)
scheduler = AsyncIOScheduler()
_scraper = FBrefScraper()


async def _refresh_job():
    logger.info("Scheduled FBref refresh starting...")
    try:
        refresh_id = await _scraper.run_full_refresh()
        logger.info(f"Scheduled refresh complete — ID {refresh_id}")
    except Exception as exc:
        logger.error(f"Scheduled refresh failed: {exc}")


def start_scheduler():
    # Runs on Jan 1, Mar 1, May 1, Jul 1, Sep 1, Nov 1 at 03:00
    scheduler.add_job(
        _refresh_job,
        CronTrigger(month="1,3,5,7,9,11", day=1, hour=3, minute=0),
        id="fbref_refresh",
        replace_existing=True,
        misfire_grace_time=3600,
    )
    scheduler.start()
    logger.info("Scheduler started — next FBref refresh scheduled.")


def stop_scheduler():
    if scheduler.running:
        scheduler.shutdown(wait=False)
