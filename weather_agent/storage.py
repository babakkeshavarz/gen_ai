from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from .models import WeatherResult


class ResultRepository:
    def __init__(self, database_path: Path):
        self._database_path = database_path
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self._database_path)

    def _initialize(self) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS weather_runs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    query TEXT,
                    normalized_query TEXT,
                    resolved_name TEXT,
                    country TEXT,
                    country_code TEXT,
                    admin1 TEXT,
                    latitude REAL,
                    longitude REAL,
                    temperature REAL,
                    unit TEXT,
                    temperature_c REAL,
                    apparent_temperature_c REAL,
                    wind_speed_10m REAL,
                    weather_code INTEGER,
                    timezone_name TEXT,
                    fetched_at_utc TEXT,
                    source TEXT,
                    geocode_confidence REAL,
                    used_cache INTEGER,
                    used_fallback_weather INTEGER,
                    alternatives_json TEXT,
                    decision_log_json TEXT,
                    alerts_json TEXT,
                    error TEXT
                )
                """
            )

    def save(self, result: WeatherResult) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO weather_runs (
                    query, normalized_query, resolved_name, country, country_code, admin1,
                    latitude, longitude, temperature, unit, temperature_c,
                    apparent_temperature_c, wind_speed_10m, weather_code, timezone_name,
                    fetched_at_utc, source, geocode_confidence, used_cache,
                    used_fallback_weather, alternatives_json, decision_log_json,
                    alerts_json, error
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    result.query,
                    result.normalized_query,
                    result.resolved_name,
                    result.country,
                    result.country_code,
                    result.admin1,
                    result.latitude,
                    result.longitude,
                    result.temperature,
                    result.unit,
                    result.temperature_c,
                    result.apparent_temperature_c,
                    result.wind_speed_10m,
                    result.weather_code,
                    result.timezone_name,
                    result.fetched_at_utc,
                    result.source,
                    result.geocode_confidence,
                    int(result.used_cache),
                    int(result.used_fallback_weather),
                    json.dumps(result.alternatives),
                    json.dumps(result.decision_log),
                    json.dumps(result.alerts),
                    result.error,
                ),
            )

    def get_last_temperature_c(self, normalized_query: str) -> float | None:
        with self._connect() as connection:
            row = connection.execute(
                """
                SELECT temperature_c
                FROM weather_runs
                WHERE normalized_query = ?
                  AND error IS NULL
                  AND temperature_c IS NOT NULL
                ORDER BY id DESC
                LIMIT 1
                """,
                (normalized_query,),
            ).fetchone()
        return float(row[0]) if row else None
