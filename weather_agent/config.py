from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(slots=True)
class AgentSettings:
    geocode_url: str = "https://geocoding-api.open-meteo.com/v1/search"
    forecast_url: str = "https://api.open-meteo.com/v1/forecast"
    timeout_seconds: int = 15
    max_retries: int = 3
    backoff_base_seconds: float = 1.0
    max_workers: int = 8
    default_unit: str = "C"
    default_country_code: str | None = None
    min_confidence: float = 0.50
    geocode_cache_ttl_seconds: int = 24 * 60 * 60
    weather_cache_ttl_seconds: int = 10 * 60
    database_path: Path = Path("weather_agent.db")
    user_agent: str = "weather-agent/1.0"
