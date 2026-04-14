from fastapi import APIRouter, BackgroundTasks, Depends
from sqlalchemy import select, desc
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.database import get_db
from app.db.models import DataRefresh, League
from app.scrapers.fbref import FBrefScraper

router = APIRouter(prefix="/data", tags=["data"])
scraper = FBrefScraper()
_refresh_running = False


@router.post("/refresh")
async def trigger_refresh(background_tasks: BackgroundTasks, db: AsyncSession = Depends(get_db)):
    """Kick off a full FBref data refresh in the background."""
    global _refresh_running
    if _refresh_running:
        return {"status": "already_running", "message": "A refresh is already in progress."}
    _refresh_running = True

    async def run():
        global _refresh_running
        try:
            await scraper.run_full_refresh()
        finally:
            _refresh_running = False

    background_tasks.add_task(run)
    return {"status": "started", "message": "Data refresh started in the background."}


@router.get("/refresh/status")
async def refresh_status(db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(DataRefresh).order_by(desc(DataRefresh.started_at)).limit(5)
    )
    refreshes = result.scalars().all()
    return [
        {
            "id":             r.id,
            "started_at":     r.started_at.isoformat() if r.started_at else None,
            "completed_at":   r.completed_at.isoformat() if r.completed_at else None,
            "status":         r.status.value,
            "leagues_done":   r.leagues_done,
            "leagues_total":  r.leagues_total,
            "error_log":      r.error_log,
        }
        for r in refreshes
    ]


@router.get("/leagues")
async def list_leagues(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(League).order_by(League.country, League.tier))
    leagues = result.scalars().all()
    return [
        {
            "id":       l.id,
            "fbref_id": l.fbref_id,
            "name":     l.name,
            "country":  l.country,
            "tier":     l.tier,
        }
        for l in leagues
    ]
