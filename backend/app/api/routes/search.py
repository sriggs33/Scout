from typing import Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy import select, or_
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.database import get_db
from app.db.models import Player, PlayerSeason, Club, League, PositionGroup
from app.engine.similarity import SimilarityEngine, SearchFilters

router = APIRouter(prefix="/search", tags=["search"])
engine = SimilarityEngine()


@router.get("/players")
async def search_players(
    q: Optional[str] = Query(None, description="Name search"),
    position_group: Optional[PositionGroup] = None,
    league: Optional[str] = Query(None, description="FBref league ID"),
    season: Optional[str] = None,
    min_minutes: int = 450,
    min_age: Optional[int] = None,
    max_age: Optional[int] = None,
    limit: int = 50,
    db: AsyncSession = Depends(get_db),
):
    """Free-text + filter search — returns a flat list of matching players."""
    stmt = (
        select(Player, PlayerSeason, Club)
        .join(PlayerSeason, PlayerSeason.player_id == Player.id)
        .join(Club, PlayerSeason.club_id == Club.id)
        .join(League, Club.league_id == League.id)
        .where(PlayerSeason.minutes >= min_minutes)
        .order_by(PlayerSeason.season.desc())
        .limit(limit)
    )

    if q:
        stmt = stmt.where(Player.name.ilike(f"%{q}%"))
    if position_group:
        stmt = stmt.where(PlayerSeason.position_group == position_group)
    if league:
        stmt = stmt.where(League.fbref_id == league)
    if season:
        stmt = stmt.where(PlayerSeason.season == season)

    result = await db.execute(stmt)
    rows = result.all()

    return [
        {
            "player_id":      pl.id,
            "name":           pl.name,
            "nationality":    pl.nationality,
            "position_group": ps.position_group.value if ps.position_group else None,
            "club":           club.name,
            "season":         ps.season,
            "minutes":        ps.minutes,
            "goals_p90":      ps.goals_p90,
            "assists_p90":    ps.assists_p90,
            "npxg_p90":       ps.npxg_p90,
            "xag_p90":        ps.xag_p90,
        }
        for pl, ps, club in rows
    ]


@router.get("/similar/{player_id}")
async def find_similar_players(
    player_id: int,
    position_group: Optional[PositionGroup] = None,
    season: Optional[str] = None,
    min_minutes: int = 450,
    possession_bucket: Optional[str] = Query(None, pattern="^(low|medium|high)$"),
    pressing_bucket: Optional[str] = Query(None, pattern="^(low|medium|high)$"),
    top_n: int = 25,
    db: AsyncSession = Depends(get_db),
):
    """Return the top_n players most similar to the given player_id."""
    filters = SearchFilters(
        position_group=position_group,
        min_minutes=min_minutes,
        season=season,
        possession_bucket=possession_bucket,
        pressing_bucket=pressing_bucket,
    )
    results = await engine.search(session=db, filters=filters, query_player_id=player_id, top_n=top_n)
    return [
        {
            "player_id":        r.player_id,
            "name":             r.name,
            "nationality":      r.nationality,
            "position_group":   r.position_group,
            "club":             r.club_name,
            "league":           r.league_name,
            "season":           r.season,
            "minutes":          r.minutes,
            "similarity_score": r.similarity_score,
            "stats":            r.stats,
        }
        for r in results
    ]


@router.post("/profile")
async def search_by_profile(
    profile: dict,
    position_group: Optional[PositionGroup] = None,
    season: Optional[str] = None,
    min_minutes: int = 450,
    possession_bucket: Optional[str] = Query(None, pattern="^(low|medium|high)$"),
    pressing_bucket: Optional[str] = Query(None, pattern="^(low|medium|high)$"),
    top_n: int = 25,
    db: AsyncSession = Depends(get_db),
):
    """
    Search by submitting an arbitrary stat profile dict.
    Useful for 'find me a CM who does X per 90, Y per 90...'
    """
    filters = SearchFilters(
        position_group=position_group,
        min_minutes=min_minutes,
        season=season,
        possession_bucket=possession_bucket,
        pressing_bucket=pressing_bucket,
    )
    results = await engine.search(session=db, filters=filters, query_stats=profile, top_n=top_n)
    return [
        {
            "player_id":        r.player_id,
            "name":             r.name,
            "nationality":      r.nationality,
            "position_group":   r.position_group,
            "club":             r.club_name,
            "league":           r.league_name,
            "season":           r.season,
            "minutes":          r.minutes,
            "similarity_score": r.similarity_score,
            "stats":            r.stats,
        }
        for r in results
    ]
