from __future__ import annotations

import threading
import time
from dataclasses import dataclass
from typing import Generic, TypeVar

T = TypeVar("T")


@dataclass(slots=True)
class _CacheRecord(Generic[T]):
    value: T
    expires_at: float


class TTLCache(Generic[T]):
    def __init__(self, ttl_seconds: int):
        self._ttl_seconds = ttl_seconds
        self._items: dict[str, _CacheRecord[T]] = {}
        self._lock = threading.Lock()

    def get(self, key: str) -> T | None:
        now = time.time()
        with self._lock:
            record = self._items.get(key)
            if record is None:
                return None
            if record.expires_at <= now:
                self._items.pop(key, None)
                return None
            return record.value

    def set(self, key: str, value: T) -> None:
        with self._lock:
            self._items[key] = _CacheRecord(value=value, expires_at=time.time() + self._ttl_seconds)
