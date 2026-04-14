from datetime import datetime
from sqlalchemy import (
    Column, Integer, Float, String, Boolean, DateTime,
    ForeignKey, UniqueConstraint, Text, Enum as SAEnum
)
from sqlalchemy.orm import DeclarativeBase, relationship
import enum


class Base(DeclarativeBase):
    pass


class PositionGroup(str, enum.Enum):
    GK = "GK"
    CB = "CB"
    FB = "FB"   # fullback / wingback
    DM = "DM"
    CM = "CM"
    AM = "AM"
    W  = "W"    # winger
    ST = "ST"


class RefreshStatus(str, enum.Enum):
    RUNNING = "running"
    COMPLETE = "complete"
    FAILED = "failed"


# ---------------------------------------------------------------------------
# Core lookup tables
# ---------------------------------------------------------------------------

class League(Base):
    __tablename__ = "leagues"

    id         = Column(Integer, primary_key=True)
    fbref_id   = Column(String, unique=True, nullable=False)   # e.g. "ENG-Premier League"
    name       = Column(String, nullable=False)
    country    = Column(String)
    tier       = Column(Integer)                               # 1 = top flight
    gender     = Column(String, default="male")

    clubs      = relationship("Club", back_populates="league")


class Club(Base):
    __tablename__ = "clubs"

    id         = Column(Integer, primary_key=True)
    fbref_id   = Column(String, unique=True, nullable=False)
    name       = Column(String, nullable=False)
    league_id  = Column(Integer, ForeignKey("leagues.id"))

    league     = relationship("League", back_populates="clubs")
    seasons    = relationship("ClubSeason", back_populates="club")
    players    = relationship("Player", back_populates="club")


class Player(Base):
    __tablename__ = "players"

    id              = Column(Integer, primary_key=True)
    fbref_id        = Column(String, unique=True, nullable=False)
    name            = Column(String, nullable=False)
    dob             = Column(String)                           # ISO date string
    nationality     = Column(String)
    position_raw    = Column(String)                           # as reported by FBref
    position_group  = Column(SAEnum(PositionGroup))
    club_id         = Column(Integer, ForeignKey("clubs.id"))
    foot            = Column(String)
    height_cm       = Column(Integer)

    club            = relationship("Club", back_populates="players")
    seasons         = relationship("PlayerSeason", back_populates="player")


# ---------------------------------------------------------------------------
# Season-level data
# ---------------------------------------------------------------------------

class ClubSeason(Base):
    """Team-level style metrics per season — used for context-aware scoring."""
    __tablename__ = "club_seasons"
    __table_args__ = (UniqueConstraint("club_id", "season"),)

    id                    = Column(Integer, primary_key=True)
    club_id               = Column(Integer, ForeignKey("clubs.id"))
    season                = Column(String, nullable=False)     # e.g. "2024-2025"

    # Possession & build-up
    possession_pct        = Column(Float)    # average % possession
    long_ball_pct         = Column(Float)    # long balls as % of all passes
    passes_per_game       = Column(Float)
    progressive_passes_p90 = Column(Float)

    # Pressing
    ppda                  = Column(Float)    # passes allowed per defensive action (lower = more press)
    high_press_pct        = Column(Float)    # % of pressures in final third

    # Tempo
    shots_p90             = Column(Float)
    crosses_p90           = Column(Float)

    club                  = relationship("Club", back_populates="seasons")


class PlayerSeason(Base):
    """All per-90 and percentage stats for a player in a given season."""
    __tablename__ = "player_seasons"
    __table_args__ = (UniqueConstraint("player_id", "club_id", "season"),)

    id               = Column(Integer, primary_key=True)
    player_id        = Column(Integer, ForeignKey("players.id"))
    club_id          = Column(Integer, ForeignKey("clubs.id"))
    season           = Column(String, nullable=False)
    position_group   = Column(SAEnum(PositionGroup))

    # ── Playing time ──────────────────────────────────────────────────────
    minutes          = Column(Integer)
    games            = Column(Integer)
    games_starts     = Column(Integer)

    # ── Standard ──────────────────────────────────────────────────────────
    goals_p90        = Column(Float)
    assists_p90      = Column(Float)
    npxg_p90         = Column(Float)    # non-penalty xG
    xag_p90          = Column(Float)    # expected assisted goals
    goal_contributions_p90 = Column(Float)

    # ── Shooting ──────────────────────────────────────────────────────────
    shots_p90        = Column(Float)
    shots_on_target_pct = Column(Float)
    npxg_per_shot    = Column(Float)

    # ── Passing ───────────────────────────────────────────────────────────
    passes_p90           = Column(Float)
    pass_completion_pct  = Column(Float)
    progressive_passes_p90 = Column(Float)
    key_passes_p90       = Column(Float)
    passes_into_final_third_p90 = Column(Float)
    passes_into_penalty_area_p90 = Column(Float)
    long_pass_completion_pct = Column(Float)
    short_pass_completion_pct = Column(Float)

    # ── Pass types ────────────────────────────────────────────────────────
    through_balls_p90   = Column(Float)
    switches_p90        = Column(Float)
    crosses_p90         = Column(Float)

    # ── Goal & shot creation ──────────────────────────────────────────────
    sca_p90             = Column(Float)    # shot-creating actions
    gca_p90             = Column(Float)    # goal-creating actions

    # ── Defensive ─────────────────────────────────────────────────────────
    tackles_p90         = Column(Float)
    tackles_won_pct     = Column(Float)
    pressures_p90       = Column(Float)
    pressure_success_pct = Column(Float)
    interceptions_p90   = Column(Float)
    blocks_p90          = Column(Float)
    clearances_p90      = Column(Float)
    aerials_won_pct     = Column(Float)

    # ── Possession / carrying ─────────────────────────────────────────────
    touches_p90             = Column(Float)
    touches_att_third_p90   = Column(Float)
    progressive_carries_p90 = Column(Float)
    carry_distance_p90      = Column(Float)
    dribbles_p90            = Column(Float)
    dribble_success_pct     = Column(Float)
    miscontrols_p90         = Column(Float)
    dispossessed_p90        = Column(Float)

    # ── Misc ──────────────────────────────────────────────────────────────
    fouls_drawn_p90     = Column(Float)
    fouls_committed_p90 = Column(Float)
    yellow_cards_p90    = Column(Float)
    red_cards_p90       = Column(Float)

    player              = relationship("Player", back_populates="seasons")
    club                = relationship("Club")


# ---------------------------------------------------------------------------
# Refresh tracking
# ---------------------------------------------------------------------------

class DataRefresh(Base):
    __tablename__ = "data_refreshes"

    id           = Column(Integer, primary_key=True)
    started_at   = Column(DateTime, default=datetime.utcnow)
    completed_at = Column(DateTime)
    status       = Column(SAEnum(RefreshStatus), default=RefreshStatus.RUNNING)
    leagues_done = Column(Integer, default=0)
    leagues_total = Column(Integer, default=0)
    error_log    = Column(Text)
