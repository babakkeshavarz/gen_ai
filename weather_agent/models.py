from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(slots=True)
class GeocodeCandidate:
    name: str | None
    country: str | None
    country_code: str | None
    admin1: str | None
    latitude: float
    longitude: float
    population: int | None
    raw: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class WeatherPayload:
    temperature: float
    temperature_c: float
    apparent_temperature_c: float | None
    wind_speed_10m: float | None
    weather_code: int | None
    timezone_name: str | None
    fetched_at_utc: str
    source: str


@dataclass(slots=True)
class WeatherResult:
    query: str
    normalized_query: str
    resolved_name: str | None
    country: str | None
    country_code: str | None
    admin1: str | None
    latitude: float | None
    longitude: float | None
    temperature: float | None
    unit: str
    temperature_c: float | None
    apparent_temperature_c: float | None
    wind_speed_10m: float | None
    weather_code: int | None
    timezone_name: str | None
    fetched_at_utc: str | None
    source: str | None
    geocode_confidence: float
    used_cache: bool
    used_fallback_weather: bool
    alternatives: list[dict[str, Any]] = field(default_factory=list)
    decision_log: list[str] = field(default_factory=list)
    alerts: list[str] = field(default_factory=list)
    error: str | None = None


@dataclass(slots=True)
class TaskRequest:
    cities: list[str] = field(default_factory=list)
    unit: str | None = None
    country_code: str | None = None
    only_country_filter: str | None = None
    min_temp_c: float | None = None
    sort_desc: bool = False
    top_n: int | None = None
    allow_low_confidence: bool = False
