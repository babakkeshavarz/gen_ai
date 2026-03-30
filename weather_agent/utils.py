from __future__ import annotations

from datetime import datetime, timezone


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def to_celsius(value: float, unit: str) -> float:
    return value if unit.upper() == "C" else (value - 32.0) * 5.0 / 9.0


def from_celsius(value_c: float, unit: str) -> float:
    return value_c if unit.upper() == "C" else (value_c * 9.0 / 5.0) + 32.0
