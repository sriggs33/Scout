from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.database import get_db
from app.db.models import Player, PlayerSeason, Club, League

router = APIRouter(prefix="/players", tags=["players"])


@router.get("/{player_id}")
async def get_player(player_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Player).where(Player.id == player_id))
    player = result.scalar_one_or_none()
    if not player:
        raise HTTPException(status_code=404, detail="Player not found")

    seasons_result = await db.execute(
        select(PlayerSeason, Club)
        .join(Club, PlayerSeason.club_id == Club.id)
        .where(PlayerSeason.player_id == player_id)
        .order_by(PlayerSeason.season.desc())
    )
    seasons = seasons_result.all()

    return {
        "id":             player.id,
        "fbref_id":       player.fbref_id,
        "name":           player.name,
        "dob":            player.dob,
        "nationality":    player.nationality,
        "position_raw":   player.position_raw,
        "position_group": player.position_group.value if player.position_group else None,
        "foot":           player.foot,
        "height_cm":      player.height_cm,
        "seasons": [
            {
                "season":      ps.season,
                "club":        club.name,
                "minutes":     ps.minutes,
                "games":       ps.games,
                "goals_p90":   ps.goals_p90,
                "assists_p90": ps.assists_p90,
                "npxg_p90":    ps.npxg_p90,
                "xag_p90":     ps.xag_p90,
                "progressive_passes_p90": ps.progressive_passes_p90,
                "progressive_carries_p90": ps.progressive_carries_p90,
                "pressures_p90": ps.pressures_p90,
                "sca_p90":     ps.sca_p90,
                "gca_p90":     ps.gca_p90,
            }
            for ps, club in seasons
        ],
    }


@router.get("/{player_id}/full-stats")
async def get_player_full_stats(
    player_id: int,
    season: str | None = None,
    db: AsyncSession = Depends(get_db),
):
    stmt = (
        select(PlayerSeason)
        .where(PlayerSeason.player_id == player_id)
        .order_by(PlayerSeason.season.desc())
    )
    if season:
        stmt = stmt.where(PlayerSeason.season == season)

    result = await db.execute(stmt)
    seasons = result.scalars().all()

    if not seasons:
        raise HTTPException(status_code=404, detail="No stats found")

    def _ps_to_dict(ps: PlayerSeason) -> dict:
        return {col: getattr(ps, col) for col in PlayerSeason.__table__.columns.keys()}

    return [_ps_to_dict(ps) for ps in seasons]
