from pydantic_settings import BaseSettings
from pathlib import Path


class Settings(BaseSettings):
    DATABASE_URL: str = "sqlite+aiosqlite:///./data/scoutdesk.db"
    FBREF_CACHE_DIR: str = "./data/fbref_cache"
    LOG_LEVEL: str = "INFO"

    # Leagues to scrape — FBref league IDs
    # Covers Big 5 + major global leagues across tiers 1-3
    FBREF_LEAGUES: list[str] = [
        "ENG-Premier League",
        "ENG-Championship",
        "ENG-League One",
        "ESP-La Liga",
        "ESP-Segunda División",
        "GER-Bundesliga",
        "GER-2. Bundesliga",
        "ITA-Serie A",
        "ITA-Serie B",
        "FRA-Ligue 1",
        "FRA-Ligue 2",
        "NED-Eredivisie",
        "POR-Primeira Liga",
        "BEL-First Division A",
        "TUR-Süper Lig",
        "GRE-Super League",
        "SCO-Scottish Premiership",
        "RUS-Premier League",
        "USA-Major League Soccer",
        "BRA-Série A",
        "ARG-Primera División",
        "MEX-Liga MX",
        "JPN-J1 League",
        "AUS-A-League Men",
        "SAU-Saudi Pro League",
    ]

    # Refresh interval in months
    REFRESH_INTERVAL_MONTHS: int = 2

    model_config = {"env_file": ".env"}


settings = Settings()
