"""
FBref scraper using the soccerdata library.

Pulls player and team stats for every configured league/season and upserts
them into the local SQLite database.
"""

import asyncio
import logging
import re
from datetime import datetime
from pathlib import Path
from typing import Optional

import pandas as pd
import soccerdata as sd
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.core.config import settings
from app.db.database import AsyncSessionLocal
from app.db.models import (
    Club, ClubSeason, DataRefresh, League,
    Player, PlayerSeason, PositionGroup, RefreshStatus,
)

logger = logging.getLogger(__name__)

# Columns we pull from each FBref stat category and the model field they map to
STAT_MAP = {
    # (fbref_col, model_field, per90)
    # Standard stats
    "goals":                     ("goals_p90",             True),
    "assists":                   ("assists_p90",            True),
    "npxg":                      ("npxg_p90",               True),
    "xg_assist":                 ("xag_p90",                True),
    # Shooting
    "shots":                     ("shots_p90",              True),
    "shots_on_target_pct":       ("shots_on_target_pct",    False),
    "npxg_per_shot":             ("npxg_per_shot",          False),
    # Passing
    "passes":                    ("passes_p90",             True),
    "passes_pct":                ("pass_completion_pct",    False),
    "progressive_passes":        ("progressive_passes_p90", True),
    "assisted_shots":            ("key_passes_p90",         True),
    "passes_into_final_third":   ("passes_into_final_third_p90", True),
    "passes_into_penalty_area":  ("passes_into_penalty_area_p90", True),
    "passes_pct_long":           ("long_pass_completion_pct", False),
    "passes_pct_short":          ("short_pass_completion_pct", False),
    "through_balls":             ("through_balls_p90",      True),
    "passes_switches":           ("switches_p90",           True),
    "crosses":                   ("crosses_p90",            True),
    # Goal & shot creation
    "sca":                       ("sca_p90",                True),
    "gca":                       ("gca_p90",                True),
    # Defensive
    "tackles":                   ("tackles_p90",            True),
    "tackles_won":               ("tackles_won_pct",        False),
    "pressures":                 ("pressures_p90",          True),
    "pressure_regains":          ("pressure_success_pct",   False),
    "interceptions":             ("interceptions_p90",      True),
    "blocks":                    ("blocks_p90",             True),
    "clearances":                ("clearances_p90",         True),
    "aerials_won_pct":           ("aerials_won_pct",        False),
    # Possession
    "touches":                   ("touches_p90",            True),
    "touches_att_3rd":           ("touches_att_third_p90",  True),
    "progressive_carries":       ("progressive_carries_p90",True),
    "carry_distance":            ("carry_distance_p90",     True),
    "dribbles_completed":        ("dribbles_p90",           True),
    "dribbles_completed_pct":    ("dribble_success_pct",    False),
    "miscontrols":               ("miscontrols_p90",        True),
    "dispossessed":              ("dispossessed_p90",       True),
    # Misc
    "fouls_drawn":               ("fouls_drawn_p90",        True),
    "fouls":                     ("fouls_committed_p90",    True),
    "yellow_cards":              ("yellow_cards_p90",       True),
    "red_cards":                 ("red_cards_p90",          True),
}

POSITION_MAP = {
    "GK":  PositionGroup.GK,
    "CB":  PositionGroup.CB,
    "LB":  PositionGroup.FB,
    "RB":  PositionGroup.FB,
    "LWB": PositionGroup.FB,
    "RWB": PositionGroup.FB,
    "DM":  PositionGroup.DM,
    "CM":  PositionGroup.CM,
    "AM":  PositionGroup.AM,
    "LM":  PositionGroup.W,
    "RM":  PositionGroup.W,
    "LW":  PositionGroup.W,
    "RW":  PositionGroup.W,
    "FW":  PositionGroup.ST,
    "CF":  PositionGroup.ST,
    "SS":  PositionGroup.AM,
}


def _map_position(raw: Optional[str]) -> Optional[PositionGroup]:
    if not raw:
        return None
    primary = raw.split(",")[0].strip().upper()
    return POSITION_MAP.get(primary)


def _current_season() -> str:
    """Return the current FBref season string, e.g. '2024-2025'."""
    now = datetime.utcnow()
    year = now.year
    # FBref seasons start in July/August
    if now.month >= 7:
        return f"{year}-{year + 1}"
    return f"{year - 1}-{year}"


class FBrefScraper:
    def __init__(self):
        self._cache_dir = Path(settings.FBREF_CACHE_DIR)
        self._cache_dir.mkdir(parents=True, exist_ok=True)

    # ------------------------------------------------------------------
    # Public entry point
    # ------------------------------------------------------------------

    async def run_full_refresh(self) -> int:
        """Scrape all configured leagues and return the refresh record ID."""
        async with AsyncSessionLocal() as session:
            refresh = DataRefresh(
                status=RefreshStatus.RUNNING,
                leagues_total=len(settings.FBREF_LEAGUES),
            )
            session.add(refresh)
            await session.commit()
            await session.refresh(refresh)
            refresh_id = refresh.id

        errors = []
        done = 0

        for league_id in settings.FBREF_LEAGUES:
            try:
                await asyncio.to_thread(self._scrape_league, league_id)
                done += 1
                logger.info(f"[{done}/{len(settings.FBREF_LEAGUES)}] {league_id} done")
            except Exception as exc:
                logger.error(f"Failed scraping {league_id}: {exc}")
                errors.append(f"{league_id}: {exc}")

            async with AsyncSessionLocal() as session:
                result = await session.get(DataRefresh, refresh_id)
                result.leagues_done = done
                await session.commit()

        async with AsyncSessionLocal() as session:
            result = await session.get(DataRefresh, refresh_id)
            result.completed_at = datetime.utcnow()
            result.status = RefreshStatus.COMPLETE if not errors else RefreshStatus.FAILED
            result.error_log = "\n".join(errors) if errors else None
            await session.commit()

        return refresh_id

    # ------------------------------------------------------------------
    # Per-league sync scrape (runs in a thread via asyncio.to_thread)
    # ------------------------------------------------------------------

    def _scrape_league(self, league_id: str):
        season = _current_season()
        logger.info(f"Scraping {league_id} {season}")

        try:
            fbref = sd.FBref(leagues=league_id, seasons=season, data_dir=self._cache_dir / "FBref")

            player_stats = self._fetch_player_stats(fbref)
            team_stats   = self._fetch_team_stats(fbref)

            # Synchronous DB writes via a sync session
            import asyncio as _asyncio
            _asyncio.run(self._upsert_league_data(league_id, season, player_stats, team_stats))

        except Exception as exc:
            raise RuntimeError(f"Scrape failed for {league_id}: {exc}") from exc

    def _fetch_player_stats(self, fbref: sd.FBref) -> pd.DataFrame:
        frames = []

        stat_getters = [
            fbref.read_player_season_stats,
        ]

        # Pull all available stat types and merge on player + team
        for getter in stat_getters:
            try:
                df = getter(stat_type="standard")
                frames.append(("standard", df))
            except Exception:
                pass

        for stat_type in ["shooting", "passing", "passing_types", "goal_shot_creation",
                          "defense", "possession", "misc"]:
            try:
                df = fbref.read_player_season_stats(stat_type=stat_type)
                frames.append((stat_type, df))
            except Exception as e:
                logger.warning(f"Could not fetch {stat_type}: {e}")

        if not frames:
            return pd.DataFrame()

        # Use standard as base and left-join the rest
        base_label, base = frames[0]
        base = base.reset_index()
        merged = base

        for label, df in frames[1:]:
            df = df.reset_index()
            common = ["player", "team", "season"]
            extra_cols = [c for c in df.columns if c not in merged.columns or c in common]
            try:
                merged = merged.merge(df[extra_cols], on=common, how="left", suffixes=("", f"_{label}"))
            except Exception as e:
                logger.warning(f"Merge failed for {label}: {e}")

        return merged

    def _fetch_team_stats(self, fbref: sd.FBref) -> pd.DataFrame:
        try:
            df = fbref.read_team_season_stats(stat_type="possession")
            return df.reset_index()
        except Exception as e:
            logger.warning(f"Could not fetch team possession stats: {e}")
            return pd.DataFrame()

    # ------------------------------------------------------------------
    # DB upsert (async)
    # ------------------------------------------------------------------

    async def _upsert_league_data(
        self,
        league_id: str,
        season: str,
        player_df: pd.DataFrame,
        team_df: pd.DataFrame,
    ):
        async with AsyncSessionLocal() as session:
            league = await self._get_or_create_league(session, league_id)
            await session.flush()

            if not team_df.empty:
                await self._upsert_team_stats(session, league, season, team_df)

            if not player_df.empty:
                await self._upsert_players(session, league, season, player_df)

            await session.commit()

    async def _get_or_create_league(self, session: AsyncSession, fbref_id: str) -> League:
        result = await session.execute(select(League).where(League.fbref_id == fbref_id))
        league = result.scalar_one_or_none()
        if not league:
            parts = fbref_id.split("-", 1)
            league = League(
                fbref_id=fbref_id,
                country=parts[0] if len(parts) == 2 else fbref_id,
                name=parts[1] if len(parts) == 2 else fbref_id,
                tier=1,
            )
            session.add(league)
        return league

    async def _get_or_create_club(self, session: AsyncSession, name: str, league: League) -> Club:
        result = await session.execute(select(Club).where(Club.name == name))
        club = result.scalar_one_or_none()
        if not club:
            club = Club(fbref_id=name, name=name, league_id=league.id)
            session.add(club)
        return club

    async def _upsert_team_stats(
        self,
        session: AsyncSession,
        league: League,
        season: str,
        df: pd.DataFrame,
    ):
        for _, row in df.iterrows():
            team_name = str(row.get("team", "")).strip()
            if not team_name:
                continue

            club = await self._get_or_create_club(session, team_name, league)
            await session.flush()

            result = await session.execute(
                select(ClubSeason).where(
                    ClubSeason.club_id == club.id,
                    ClubSeason.season == season,
                )
            )
            cs = result.scalar_one_or_none()
            if not cs:
                cs = ClubSeason(club_id=club.id, season=season)
                session.add(cs)

            cs.possession_pct = _safe_float(row, "poss")
            cs.passes_per_game = _safe_float(row, "passes")
            cs.progressive_passes_p90 = _safe_float(row, "progressive_passes")

    async def _upsert_players(
        self,
        session: AsyncSession,
        league: League,
        season: str,
        df: pd.DataFrame,
    ):
        for _, row in df.iterrows():
            fbref_id = str(row.get("player_id", row.get("player", ""))).strip()
            name     = str(row.get("player", "")).strip()
            team     = str(row.get("team", "")).strip()

            if not fbref_id or not name:
                continue

            minutes = _safe_int(row, "minutes")
            if minutes is not None and minutes < 90:
                continue  # skip players with less than 90 minutes

            club = await self._get_or_create_club(session, team, league)
            await session.flush()

            # Player record
            result = await session.execute(select(Player).where(Player.fbref_id == fbref_id))
            player = result.scalar_one_or_none()
            if not player:
                player = Player(fbref_id=fbref_id, name=name)
                session.add(player)

            player.club_id       = club.id
            player.nationality   = str(row.get("nationality", ""))
            player.position_raw  = str(row.get("position", ""))
            player.position_group = _map_position(player.position_raw)
            if row.get("age"):
                try:
                    player.dob = str(row["age"])
                except Exception:
                    pass
            await session.flush()

            # PlayerSeason record
            result = await session.execute(
                select(PlayerSeason).where(
                    PlayerSeason.player_id == player.id,
                    PlayerSeason.club_id == club.id,
                    PlayerSeason.season == season,
                )
            )
            ps = result.scalar_one_or_none()
            if not ps:
                ps = PlayerSeason(
                    player_id=player.id,
                    club_id=club.id,
                    season=season,
                    position_group=player.position_group,
                )
                session.add(ps)

            ps.minutes      = minutes or 0
            ps.games        = _safe_int(row, "games") or 0
            ps.games_starts = _safe_int(row, "games_starts") or 0

            mins = ps.minutes or 1  # avoid div/0

            for fbref_col, (model_field, is_raw) in STAT_MAP.items():
                val = _safe_float(row, fbref_col)
                if val is None:
                    continue
                if is_raw:
                    # Convert cumulative to per-90
                    setattr(ps, model_field, round(val / mins * 90, 3))
                else:
                    setattr(ps, model_field, round(val, 3))

            # Derived
            if ps.goals_p90 is not None and ps.assists_p90 is not None:
                ps.goal_contributions_p90 = round(ps.goals_p90 + ps.assists_p90, 3)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _safe_float(row, col: str) -> Optional[float]:
    val = row.get(col)
    if val is None or (isinstance(val, float) and pd.isna(val)):
        return None
    try:
        return float(val)
    except (ValueError, TypeError):
        return None


def _safe_int(row, col: str) -> Optional[int]:
    v = _safe_float(row, col)
    return int(v) if v is not None else None
