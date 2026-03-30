from __future__ import annotations

import logging
from concurrent.futures import ThreadPoolExecutor, as_completed

from .cache import TTLCache
from .config import AgentSettings
from .errors import GeocodingError, LowConfidenceMatchError, WeatherAgentError
from .models import GeocodeCandidate, TaskRequest, WeatherResult
from .open_meteo import OpenMeteoClient
from .parser import TaskParser
from .storage import ResultRepository
from .utils import utc_now_iso

LOGGER = logging.getLogger(__name__)


class WeatherAgent:
    def __init__(self, settings: AgentSettings | None = None):
        self.settings = settings or AgentSettings()
        self.client = OpenMeteoClient(self.settings)
        self.repository = ResultRepository(self.settings.database_path)
        self.geocode_cache: TTLCache[tuple[GeocodeCandidate, float, list[dict[str, object]]]] = TTLCache(
            self.settings.geocode_cache_ttl_seconds
        )
        self.weather_cache: TTLCache[tuple[object, bool]] = TTLCache(
            self.settings.weather_cache_ttl_seconds
        )

    def fetch_city_temperature(
        self,
        city: str,
        unit: str | None = None,
        country_code: str | None = None,
        allow_low_confidence: bool = False,
    ) -> WeatherResult:
        normalized_query = TaskParser.normalize_city(city)
        chosen_unit = (unit or self.settings.default_unit).upper()
        decision_log: list[str] = []

        try:
            candidate, confidence, alternatives, geocode_cache_hit = self._resolve_city(
                normalized_query, country_code, decision_log
            )
            if confidence < self.settings.min_confidence and not allow_low_confidence:
                raise LowConfidenceMatchError(
                    f"Low confidence geocode match ({confidence:.2f}) for '{normalized_query}'"
                )

            weather, weather_cache_hit, used_fallback = self._get_weather(
                candidate.latitude,
                candidate.longitude,
                chosen_unit,
                decision_log,
            )
            result = WeatherResult(
                query=city,
                normalized_query=normalized_query,
                resolved_name=candidate.name,
                country=candidate.country,
                country_code=candidate.country_code,
                admin1=candidate.admin1,
                latitude=candidate.latitude,
                longitude=candidate.longitude,
                temperature=weather.temperature,
                unit=chosen_unit,
                temperature_c=weather.temperature_c,
                apparent_temperature_c=weather.apparent_temperature_c,
                wind_speed_10m=weather.wind_speed_10m,
                weather_code=weather.weather_code,
                timezone_name=weather.timezone_name,
                fetched_at_utc=weather.fetched_at_utc,
                source=weather.source,
                geocode_confidence=confidence,
                used_cache=geocode_cache_hit or weather_cache_hit,
                used_fallback_weather=used_fallback,
                alternatives=alternatives,
                decision_log=decision_log,
                alerts=self._evaluate_alerts(normalized_query, weather.temperature_c),
                error=None,
            )
            self.repository.save(result)
            return result
        except WeatherAgentError as exc:
            LOGGER.info("Weather lookup failed for %s: %s", normalized_query, exc)
            failure = WeatherResult(
                query=city,
                normalized_query=normalized_query,
                resolved_name=None,
                country=None,
                country_code=None,
                admin1=None,
                latitude=None,
                longitude=None,
                temperature=None,
                unit=chosen_unit,
                temperature_c=None,
                apparent_temperature_c=None,
                wind_speed_10m=None,
                weather_code=None,
                timezone_name=None,
                fetched_at_utc=utc_now_iso(),
                source=None,
                geocode_confidence=0.0,
                used_cache=False,
                used_fallback_weather=False,
                alternatives=[],
                decision_log=decision_log + [f"Failed with error: {exc}"],
                alerts=[],
                error=str(exc),
            )
            self.repository.save(failure)
            return failure

    def fetch_many(
        self,
        cities: list[str],
        unit: str | None = None,
        country_code: str | None = None,
        allow_low_confidence: bool = False,
    ) -> list[WeatherResult]:
        normalized = TaskParser.normalize_cities(cities)
        results: list[WeatherResult] = []
        with ThreadPoolExecutor(max_workers=self.settings.max_workers) as executor:
            futures = {
                executor.submit(
                    self.fetch_city_temperature,
                    city,
                    unit,
                    country_code,
                    allow_low_confidence,
                ): city
                for city in normalized
            }
            for future in as_completed(futures):
                results.append(future.result())
        return results

    def run_task(self, request: TaskRequest | None = None, raw_command: str | None = None) -> list[WeatherResult]:
        task = request or TaskRequest()
        if raw_command:
            parsed = TaskParser.parse(raw_command)
            task = TaskRequest(
                cities=task.cities or parsed.cities,
                unit=task.unit or parsed.unit,
                country_code=task.country_code or parsed.country_code,
                only_country_filter=task.only_country_filter or parsed.only_country_filter,
                min_temp_c=task.min_temp_c if task.min_temp_c is not None else parsed.min_temp_c,
                sort_desc=task.sort_desc or parsed.sort_desc,
                top_n=task.top_n or parsed.top_n,
                allow_low_confidence=task.allow_low_confidence or parsed.allow_low_confidence,
            )

        results = self.fetch_many(
            cities=task.cities,
            unit=task.unit,
            country_code=task.country_code,
            allow_low_confidence=task.allow_low_confidence,
        )
        successful = [item for item in results if item.error is None and item.temperature_c is not None]

        if task.only_country_filter:
            successful = [
                item for item in successful if (item.country_code or "").upper() == task.only_country_filter.upper()
            ]
        if task.min_temp_c is not None:
            successful = [item for item in successful if item.temperature_c is not None and item.temperature_c >= task.min_temp_c]

        successful.sort(key=lambda item: item.temperature_c or -9999.0, reverse=task.sort_desc)
        if task.top_n is not None:
            successful = successful[: task.top_n]
        return successful

    def summarize_results(self, results: list[WeatherResult]) -> str:
        if not results:
            return "No matching valid results."

        lines: list[str] = []
        for item in results:
            parts = [p for p in [item.resolved_name, item.admin1, item.country] if p]
            location = ", ".join(parts)
            flags = []
            if item.used_cache:
                flags.append("cache")
            if item.used_fallback_weather:
                flags.append("hourly-fallback")
            if item.alerts:
                flags.append(f"alerts={'; '.join(item.alerts)}")
            suffix = f" | {' | '.join(flags)}" if flags else ""
            lines.append(
                f"{item.query} -> {location}: {item.temperature:.1f} °{item.unit} | confidence={item.geocode_confidence:.2f}{suffix}"
            )
        return "\n".join(lines)

    def _resolve_city(
        self,
        city: str,
        country_code: str | None,
        decision_log: list[str],
    ) -> tuple[GeocodeCandidate, float, list[dict[str, object]], bool]:
        cache_key = f"{city.lower()}|{(country_code or self.settings.default_country_code or '').upper()}"
        cached = self.geocode_cache.get(cache_key)
        if cached is not None:
            decision_log.append(f"Geocode cache hit for {city}")
            candidate, confidence, alternatives = cached
            return candidate, confidence, alternatives, True

        preferred_country = country_code or self.settings.default_country_code
        candidates = self.client.geocode(city, preferred_country, decision_log)
        best, confidence = self._rank_candidates(city, candidates, preferred_country, decision_log)
        alternatives = [
            {
                "name": candidate.name,
                "country": candidate.country,
                "country_code": candidate.country_code,
                "admin1": candidate.admin1,
                "latitude": candidate.latitude,
                "longitude": candidate.longitude,
                "population": candidate.population,
            }
            for candidate in candidates
            if not (candidate.name == best.name and candidate.latitude == best.latitude and candidate.longitude == best.longitude)
        ][:3]
        self.geocode_cache.set(cache_key, (best, confidence, alternatives))
        return best, confidence, alternatives, False

    def _get_weather(
        self,
        latitude: float,
        longitude: float,
        unit: str,
        decision_log: list[str],
    ):
        cache_key = f"{latitude:.4f},{longitude:.4f},{unit.upper()}"
        cached = self.weather_cache.get(cache_key)
        if cached is not None:
            decision_log.append(f"Weather cache hit for ({latitude:.4f}, {longitude:.4f}) {unit}")
            weather, used_fallback = cached
            return weather, True, used_fallback
        weather, used_fallback = self.client.fetch_weather(latitude, longitude, unit, decision_log)
        self.weather_cache.set(cache_key, (weather, used_fallback))
        return weather, False, used_fallback

    def _rank_candidates(
        self,
        query: str,
        candidates: list[GeocodeCandidate],
        preferred_country_code: str | None,
        decision_log: list[str],
    ) -> tuple[GeocodeCandidate, float]:
        query_lower = query.lower()
        scored: list[tuple[float, GeocodeCandidate]] = []
        for candidate in candidates:
            score = 0.0
            if candidate.name and candidate.name.lower() == query_lower:
                score += 0.45
            elif candidate.name and query_lower in candidate.name.lower():
                score += 0.25
            if preferred_country_code and candidate.country_code and candidate.country_code.upper() == preferred_country_code.upper():
                score += 0.25
            population = candidate.population or 0
            if population > 1_000_000:
                score += 0.20
            elif population > 100_000:
                score += 0.10
            elif population > 10_000:
                score += 0.05
            if candidate.admin1:
                score += 0.03
            scored.append((score, candidate))

        scored.sort(key=lambda item: (item[0], item[1].population or 0), reverse=True)
        best_score, best = scored[0]
        confidence = min(best_score, 0.98)
        if len(scored) > 1:
            gap = best_score - scored[1][0]
            if gap < 0.10:
                confidence -= 0.18
            elif gap < 0.20:
                confidence -= 0.08
        confidence = max(0.05, min(confidence, 0.99))
        decision_log.append(
            f"Ranked {len(candidates)} geocode candidates. Selected {best.name}, {best.country} with confidence {confidence:.2f}."
        )
        return best, confidence

    def _evaluate_alerts(self, normalized_query: str, temperature_c: float) -> list[str]:
        alerts: list[str] = []
        if temperature_c <= 0.0:
            alerts.append("Temperature is at or below freezing.")
        previous = self.repository.get_last_temperature_c(normalized_query)
        if previous is not None and abs(temperature_c - previous) >= 10.0:
            alerts.append(f"Temperature changed by {abs(temperature_c - previous):.1f} C since the previous stored run.")
        return alerts
