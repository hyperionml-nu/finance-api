from __future__ import annotations

from collections import OrderedDict
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from threading import Lock
from typing import Any

from core.config import settings


UTC = timezone.utc


@dataclass(slots=True)
class CacheEntry:
    value: Any
    cached_at: datetime
    expires_at: datetime

    @property
    def cached_at_iso(self) -> str:
        return self.cached_at.isoformat()


class TTLCache:
    def __init__(self, max_entries: int = 512) -> None:
        self.max_entries = max_entries
        self._entries: OrderedDict[str, CacheEntry] = OrderedDict()
        self._lock = Lock()

    def get(self, key: str) -> CacheEntry | None:
        now = datetime.now(tz=UTC)

        with self._lock:
            entry = self._entries.get(key)
            if entry is None:
                return None

            if entry.expires_at <= now:
                self._entries.pop(key, None)
                return None

            self._entries.move_to_end(key)
            return entry

    def set(self, key: str, value: Any, ttl_seconds: int) -> CacheEntry:
        now = datetime.now(tz=UTC)
        entry = CacheEntry(
            value=value,
            cached_at=now,
            expires_at=now + timedelta(seconds=ttl_seconds),
        )

        with self._lock:
            self._entries[key] = entry
            self._entries.move_to_end(key)
            self._prune_locked(now)
            return entry

    def clear(self) -> None:
        with self._lock:
            self._entries.clear()

    def _prune_locked(self, now: datetime) -> None:
        expired_keys = [
            key for key, entry in self._entries.items() if entry.expires_at <= now
        ]
        for key in expired_keys:
            self._entries.pop(key, None)

        while len(self._entries) > self.max_entries:
            self._entries.popitem(last=False)


finance_cache = TTLCache(max_entries=settings.cache_max_entries)
