"""
Context-aware player similarity engine.

Steps:
  1. Build a feature vector for each player weighted by their position group.
  2. Adjust raw stats for team context (possession bucket, pressing intensity,
     long-ball tendency) so that a striker on a low-possession team is compared
     fairly against one on a high-possession team.
  3. Z-score normalise within position group.
  4. Compute cosine similarity between a query vector and the full pool.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Optional

import numpy as np
import pandas as pd
from sklearn.metrics.pairwise import cosine_similarity
from sklearn.preprocessing import StandardScaler
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.db.models import Club, ClubSeason, Player, PlayerSeason, PositionGroup

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Feature definitions per position group
# (stat model fields → weight in the feature vector)
# ---------------------------------------------------------------------------

_SHARED = {
    "goals_p90":              0.5,
    "assists_p90":            0.5,
    "goal_contributions_p90": 0.5,
    "progressive_carries_p90": 0.8,
    "dribble_success_pct":    0.6,
    "fouls_drawn_p90":        0.3,
}

POSITION_FEATURES: dict[PositionGroup, dict[str, float]] = {
    PositionGroup.GK: {
        "aerials_won_pct":         1.5,
        "clearances_p90":          1.2,
        "long_pass_completion_pct":1.0,
        "passes_p90":              0.8,
        "progressive_passes_p90":  0.7,
    },
    PositionGroup.CB: {
        "aerials_won_pct":             1.5,
        "clearances_p90":              1.3,
        "interceptions_p90":           1.3,
        "tackles_p90":                 1.2,
        "blocks_p90":                  1.0,
        "progressive_passes_p90":      1.0,
        "progressive_carries_p90":     0.8,
        "pass_completion_pct":         0.9,
        "pressures_p90":               0.6,
        **_SHARED,
    },
    PositionGroup.FB: {
        "crosses_p90":                 1.4,
        "progressive_carries_p90":     1.3,
        "tackles_p90":                 1.1,
        "interceptions_p90":           1.0,
        "progressive_passes_p90":      1.0,
        "sca_p90":                     0.9,
        "touches_att_third_p90":       0.8,
        "pass_completion_pct":         0.8,
        **_SHARED,
    },
    PositionGroup.DM: {
        "pressures_p90":               1.4,
        "pressure_success_pct":        1.2,
        "tackles_p90":                 1.3,
        "interceptions_p90":           1.2,
        "passes_p90":                  1.0,
        "pass_completion_pct":         1.0,
        "progressive_passes_p90":      0.9,
        "aerials_won_pct":             0.7,
        "blocks_p90":                  0.8,
        **_SHARED,
    },
    PositionGroup.CM: {
        "progressive_passes_p90":      1.4,
        "key_passes_p90":              1.2,
        "sca_p90":                     1.2,
        "passes_into_final_third_p90": 1.1,
        "pass_completion_pct":         1.0,
        "pressures_p90":               0.9,
        "progressive_carries_p90":     1.0,
        "touches_p90":                 0.7,
        **_SHARED,
    },
    PositionGroup.AM: {
        "key_passes_p90":              1.5,
        "sca_p90":                     1.4,
        "gca_p90":                     1.3,
        "through_balls_p90":           1.2,
        "xag_p90":                     1.2,
        "progressive_carries_p90":     1.1,
        "dribbles_p90":                1.0,
        "touches_att_third_p90":       0.9,
        **_SHARED,
    },
    PositionGroup.W: {
        "dribbles_p90":                1.5,
        "dribble_success_pct":         1.3,
        "crosses_p90":                 1.2,
        "sca_p90":                     1.2,
        "progressive_carries_p90":     1.2,
        "touches_att_third_p90":       1.1,
        "npxg_p90":                    1.0,
        "shots_p90":                   0.9,
        **_SHARED,
    },
    PositionGroup.ST: {
        "npxg_p90":                    1.5,
        "goals_p90":                   1.4,
        "shots_p90":                   1.3,
        "shots_on_target_pct":         1.2,
        "npxg_per_shot":               1.1,
        "aerials_won_pct":             0.9,
        "touches_att_third_p90":       0.8,
        "progressive_carries_p90":     0.8,
        **_SHARED,
    },
}


@dataclass
class SearchFilters:
    position_group: Optional[PositionGroup] = None
    min_minutes: int = 450
    max_age: Optional[int] = None
    min_age: Optional[int] = None
    leagues: Optional[list[str]] = None        # list of fbref league IDs
    season: Optional[str] = None               # e.g. "2024-2025"
    # Team context filters (optional — narrow the pool to contextually similar players)
    possession_bucket: Optional[str] = None    # "low" | "medium" | "high"
    pressing_bucket: Optional[str] = None      # "low" | "medium" | "high"


@dataclass
class PlayerResult:
    player_id: int
    fbref_id: str
    name: str
    age: Optional[str]
    nationality: Optional[str]
    position_raw: Optional[str]
    position_group: Optional[str]
    club_name: str
    league_name: str
    season: str
    minutes: int
    similarity_score: float
    stats: dict = field(default_factory=dict)


# ---------------------------------------------------------------------------
# Team context bucketing
# ---------------------------------------------------------------------------

def _possession_bucket(pct: Optional[float]) -> str:
    if pct is None:
        return "medium"
    if pct < 45:
        return "low"
    if pct > 55:
        return "high"
    return "medium"


def _pressing_bucket(ppda: Optional[float]) -> str:
    """PPDA: lower value = more pressing."""
    if ppda is None:
        return "medium"
    if ppda < 9:
        return "high"
    if ppda > 13:
        return "low"
    return "medium"


# Context adjustment multipliers: stat_field → {bucket → multiplier}
# These dampen or amplify stats to account for the team environment.
CONTEXT_ADJUSTMENTS: dict[str, dict[str, float]] = {
    "passes_p90": {
        "possession_low":  1.10,
        "possession_high": 0.92,
    },
    "progressive_passes_p90": {
        "possession_low":  1.08,
        "possession_high": 0.94,
    },
    "pressures_p90": {
        "pressing_high": 0.90,   # high-press teams inflate individual pressure counts
        "pressing_low":  1.12,
    },
    "npxg_p90": {
        "possession_low":  1.08,   # fewer chances on low-poss teams, so each is worth more
        "possession_high": 0.95,
    },
    "goals_p90": {
        "possession_low":  1.06,
        "possession_high": 0.96,
    },
}


def _apply_context(stats: dict, poss_bucket: str, press_bucket: str) -> dict:
    adjusted = dict(stats)
    for stat, buckets in CONTEXT_ADJUSTMENTS.items():
        key_poss  = f"possession_{poss_bucket}"
        key_press = f"pressing_{press_bucket}"
        mult = buckets.get(key_poss, buckets.get(key_press, 1.0))
        if stat in adjusted and adjusted[stat] is not None:
            adjusted[stat] = round(adjusted[stat] * mult, 4)
    return adjusted


# ---------------------------------------------------------------------------
# Engine
# ---------------------------------------------------------------------------

class SimilarityEngine:

    async def search(
        self,
        session: AsyncSession,
        filters: SearchFilters,
        query_player_id: Optional[int] = None,
        query_stats: Optional[dict] = None,
        top_n: int = 25,
    ) -> list[PlayerResult]:
        """
        Return the top_n most similar players given either:
          - a query_player_id (compare against that player's own stats), or
          - a query_stats dict (ad-hoc stat targets from the UI).
        """
        rows = await self._fetch_candidates(session, filters)
        if not rows:
            return []

        pos_group = filters.position_group
        if pos_group is None and query_player_id:
            for r in rows:
                if r["player_id"] == query_player_id:
                    pos_group = r["position_group"]
                    break

        feature_cols = list(POSITION_FEATURES.get(pos_group, _SHARED).keys()) if pos_group else list(_SHARED.keys())
        weights      = np.array([POSITION_FEATURES.get(pos_group, _SHARED).get(c, 1.0) for c in feature_cols])

        # Build matrix
        records = []
        for r in rows:
            poss_b  = _possession_bucket(r.get("possession_pct"))
            press_b = _pressing_bucket(r.get("ppda"))
            adjusted = _apply_context({c: r.get(c) for c in feature_cols}, poss_b, press_b)
            vec = [adjusted.get(c) or 0.0 for c in feature_cols]
            records.append({"meta": r, "vec": vec})

        X = np.array([rec["vec"] for rec in records], dtype=float)
        X = X * weights  # apply position-specific weights

        # Normalise
        scaler = StandardScaler()
        X_norm = scaler.fit_transform(X)

        # Query vector
        if query_player_id is not None:
            idx = next((i for i, r in enumerate(records) if r["meta"]["player_id"] == query_player_id), None)
            if idx is None:
                return []
            q_vec = X_norm[idx].reshape(1, -1)
        elif query_stats is not None:
            poss_b  = _possession_bucket(query_stats.get("possession_pct"))
            press_b = _pressing_bucket(query_stats.get("ppda"))
            adj = _apply_context({c: query_stats.get(c, 0.0) for c in feature_cols}, poss_b, press_b)
            raw_q = np.array([adj.get(c, 0.0) for c in feature_cols], dtype=float) * weights
            q_vec = scaler.transform(raw_q.reshape(1, -1))
        else:
            return []

        sims = cosine_similarity(q_vec, X_norm)[0]

        # Sort descending; exclude the query player itself
        ranked = sorted(
            ((score, i) for i, score in enumerate(sims) if records[i]["meta"]["player_id"] != query_player_id),
            reverse=True,
        )[:top_n]

        results = []
        for score, i in ranked:
            m = records[i]["meta"]
            results.append(PlayerResult(
                player_id=m["player_id"],
                fbref_id=m["fbref_id"],
                name=m["name"],
                age=m.get("dob"),
                nationality=m.get("nationality"),
                position_raw=m.get("position_raw"),
                position_group=m.get("position_group").value if m.get("position_group") else None,
                club_name=m.get("club_name", ""),
                league_name=m.get("league_name", ""),
                season=m.get("season", ""),
                minutes=m.get("minutes", 0),
                similarity_score=round(float(score), 4),
                stats={c: m.get(c) for c in feature_cols},
            ))

        return results

    # ------------------------------------------------------------------
    # DB fetch
    # ------------------------------------------------------------------

    async def _fetch_candidates(self, session: AsyncSession, filters: SearchFilters) -> list[dict]:
        stmt = (
            select(
                PlayerSeason,
                Player,
                Club,
                ClubSeason,
            )
            .join(Player, PlayerSeason.player_id == Player.id)
            .join(Club, PlayerSeason.club_id == Club.id)
            .outerjoin(
                ClubSeason,
                (ClubSeason.club_id == Club.id) & (ClubSeason.season == PlayerSeason.season),
            )
            .where(PlayerSeason.minutes >= filters.min_minutes)
        )

        if filters.position_group:
            stmt = stmt.where(PlayerSeason.position_group == filters.position_group)
        if filters.season:
            stmt = stmt.where(PlayerSeason.season == filters.season)
        if filters.possession_bucket:
            # Filter by team possession bucket
            if filters.possession_bucket == "low":
                stmt = stmt.where(ClubSeason.possession_pct < 45)
            elif filters.possession_bucket == "high":
                stmt = stmt.where(ClubSeason.possession_pct > 55)
            else:
                stmt = stmt.where(ClubSeason.possession_pct.between(45, 55))
        if filters.pressing_bucket:
            if filters.pressing_bucket == "high":
                stmt = stmt.where(ClubSeason.ppda < 9)
            elif filters.pressing_bucket == "low":
                stmt = stmt.where(ClubSeason.ppda > 13)

        result = await session.execute(stmt)
        rows = result.all()

        output = []
        for ps, pl, club, cs in rows:
            row = {
                "player_id":     pl.id,
                "fbref_id":      pl.fbref_id,
                "name":          pl.name,
                "dob":           pl.dob,
                "nationality":   pl.nationality,
                "position_raw":  pl.position_raw,
                "position_group": ps.position_group,
                "club_name":     club.name,
                "league_name":   club.league_id,
                "season":        ps.season,
                "minutes":       ps.minutes,
                "possession_pct": cs.possession_pct if cs else None,
                "ppda":          cs.ppda if cs else None,
            }
            # Flatten all PlayerSeason stat columns
            for col in PlayerSeason.__table__.columns.keys():
                if col not in row:
                    row[col] = getattr(ps, col, None)

            output.append(row)

        return output
