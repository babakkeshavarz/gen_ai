from __future__ import annotations

import logging
import time
from typing import Any

import requests

from .config import AgentSettings
from .errors import GeocodingError, WeatherLookupError
from .models import GeocodeCandidate, WeatherPayload
from .utils import to_celsius, utc_now_iso

LOGGER = logging.getLogger(__name__)


class OpenMeteoClient:
    def __init__(self, settings: AgentSettings, session: requests.Session | None = None):
        self._settings = settings
        self._session = session or requests.Session()
        self._session.headers.update({"User-Agent": settings.user_agent})

    def geocode(self, city: str, country_code: str | None, decision_log: list[str]) -> list[GeocodeCandidate]:
        params: dict[str, Any] = {
            "name": city,
            "count": 5,
            "language": "en",
            "format": "json",
        }
        if country_code:
            params["countryCode"] = country_code

        payload = self._get_json(self._settings.geocode_url, params, decision_log)
        results = payload.get("results", [])
        if not results:
            raise GeocodingError(f"City not found: {city}")

        return [
            GeocodeCandidate(
                name=item.get("name"),
                country=item.get("country"),
                country_code=item.get("country_code"),
                admin1=item.get("admin1"),
                latitude=float(item["latitude"]),
                longitude=float(item["longitude"]),
                population=item.get("population"),
                raw=item,
            )
            for item in results
        ]

    def fetch_weather(self, latitude: float, longitude: float, unit: str, decision_log: list[str]) -> tuple[WeatherPayload, bool]:
        params: dict[str, Any] = {
            "latitude": latitude,
            "longitude": longitude,
            "current": "temperature_2m,apparent_temperature,wind_speed_10m,weather_code",
            "timezone": "auto",
            "temperature_unit": "fahrenheit" if unit.upper() == "F" else "celsius",
            "wind_speed_unit": "kmh",
        }
        payload = self._get_json(self._settings.forecast_url, params, decision_log)
        current = payload.get("current")
        if current and "temperature_2m" in current:
            return self._map_current_payload(payload, unit), False

        decision_log.append("Current weather payload missing. Falling back to hourly data.")
        fallback_params: dict[str, Any] = {
            "latitude": latitude,
            "longitude": longitude,
            "hourly": "temperature_2m,apparent_temperature,wind_speed_10m,weather_code",
            "timezone": "auto",
            "forecast_days": 1,
            "temperature_unit": "fahrenheit" if unit.upper() == "F" else "celsius",
            "wind_speed_unit": "kmh",
        }
        fallback = self._get_json(self._settings.forecast_url, fallback_params, decision_log)
        hourly = fallback.get("hourly", {})
        temperatures = hourly.get("temperature_2m") or []
        if not temperatures:
            raise WeatherLookupError("Temperature data not available from current or hourly weather")

        apparent = hourly.get("apparent_temperature") or []
        wind = hourly.get("wind_speed_10m") or []
        codes = hourly.get("weather_code") or []

        weather = WeatherPayload(
            temperature=float(temperatures[0]),
            temperature_c=to_celsius(float(temperatures[0]), unit),
            apparent_temperature_c=to_celsius(float(apparent[0]), unit) if apparent else None,
            wind_speed_10m=float(wind[0]) if wind else None,
            weather_code=int(codes[0]) if codes else None,
            timezone_name=fallback.get("timezone"),
            fetched_at_utc=utc_now_iso(),
            source="open-meteo-hourly-fallback",
        )
        self._validate_weather(weather)
        return weather, True

    def _map_current_payload(self, payload: dict[str, Any], unit: str) -> WeatherPayload:
        current = payload["current"]
        weather = WeatherPayload(
            temperature=float(current["temperature_2m"]),
            temperature_c=to_celsius(float(current["temperature_2m"]), unit),
            apparent_temperature_c=to_celsius(float(current["apparent_temperature"]), unit)
            if current.get("apparent_temperature") is not None else None,
            wind_speed_10m=float(current["wind_speed_10m"]) if current.get("wind_speed_10m") is not None else None,
            weather_code=int(current["weather_code"]) if current.get("weather_code") is not None else None,
            timezone_name=payload.get("timezone"),
            fetched_at_utc=utc_now_iso(),
            source="open-meteo-current",
        )
        self._validate_weather(weather)
        return weather

    def _validate_weather(self, weather: WeatherPayload) -> None:
        if weather.temperature_c < -80.0 or weather.temperature_c > 60.0:
            raise WeatherLookupError(f"Suspicious temperature value: {weather.temperature_c} C")

    def _get_json(self, url: str, params: dict[str, Any], decision_log: list[str]) -> dict[str, Any]:
        last_error: Exception | None = None
        for attempt in range(1, self._settings.max_retries + 1):
            try:
                decision_log.append(f"HTTP GET {url} attempt {attempt} params={params}")
                response = self._session.get(url, params=params, timeout=self._settings.timeout_seconds)
                response.raise_for_status()
                return response.json()
            except Exception as exc:  # pragma: no cover - network branch
                last_error = exc
                LOGGER.warning("Request failed on attempt %s for %s: %s", attempt, url, exc)
                decision_log.append(f"Attempt {attempt} failed: {exc}")
                if attempt < self._settings.max_retries:
                    time.sleep(self._settings.backoff_base_seconds * (2 ** (attempt - 1)))
        raise WeatherLookupError(f"Request failed after retries: {last_error}")
