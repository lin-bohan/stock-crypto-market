import asyncio
import time
from typing import Awaitable, Callable, TypeVar

T = TypeVar("T")


class TTLCache:
    """In-memory cache with per-key TTL and in-flight de-duplication.

    Concurrent callers for the same key await one shared fetch instead of
    fanning out multiple identical upstream requests.
    """

    def __init__(self) -> None:
        self._values: dict[str, tuple[float, object]] = {}
        self._locks: dict[str, asyncio.Lock] = {}

    def _lock_for(self, key: str) -> asyncio.Lock:
        lock = self._locks.get(key)
        if lock is None:
            lock = asyncio.Lock()
            self._locks[key] = lock
        return lock

    async def get_or_fetch(
        self, key: str, ttl_seconds: float, fetch_fn: Callable[[], Awaitable[T]]
    ) -> T:
        cached = self._values.get(key)
        if cached is not None:
            expires_at, value = cached
            if expires_at > time.monotonic():
                return value  # type: ignore[return-value]

        async with self._lock_for(key):
            cached = self._values.get(key)
            if cached is not None:
                expires_at, value = cached
                if expires_at > time.monotonic():
                    return value  # type: ignore[return-value]

            value = await fetch_fn()
            self._values[key] = (time.monotonic() + ttl_seconds, value)
            return value

    def set(self, key: str, value: object, ttl_seconds: float) -> None:
        self._values[key] = (time.monotonic() + ttl_seconds, value)

    def invalidate(self, key: str) -> None:
        self._values.pop(key, None)


cache = TTLCache()
