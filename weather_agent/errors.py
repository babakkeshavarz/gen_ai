class WeatherAgentError(Exception):
    """Base exception for the package."""


class GeocodingError(WeatherAgentError):
    """Raised when location resolution fails."""


class WeatherLookupError(WeatherAgentError):
    """Raised when weather retrieval fails."""


class LowConfidenceMatchError(WeatherAgentError):
    """Raised when a geocoding match is below the configured threshold."""
