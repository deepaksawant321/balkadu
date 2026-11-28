"""Small key-value abstraction over Redis (production) with an in-process
implementation for development and tests. Used for OTP state, rate limits and
lockouts. Nothing stored here is the only copy of important data."""

from __future__ import annotations

import asyncio
import time
from typing import Protocol


class KeyValueStore(Protocol):
    async def get(self, key: str) -> str | None: ...
    async def set(self, key: str, value: str, ttl_s: int) -> None: ...
    async def set_if_absent(self, key: str, value: str, ttl_s: int) -> bool: ...
    async def incr(self, key: str, ttl_s: int) -> int:
        """Increment and return the counter; the TTL is set when the key is created."""
        ...

    async def ttl(self, key: str) -> int: ...
    async def delete(self, *keys: str) -> None: ...
    async def close(self) -> None: ...


class InMemoryKV:
    """Process-local store with TTLs. Not shared between processes: dev/test only."""

    def __init__(self) -> None:
        self._data: dict[str, tuple[str, float]] = {}
        self._lock = asyncio.Lock()

    def _live(self, key: str) -> tuple[str, float] | None:
        item = self._data.get(key)
        if item is None:
            return None
        if item[1] <= time.monotonic():
            self._data.pop(key, None)
            return None
        return item

    async def get(self, key: str) -> str | None:
        item = self._live(key)
        return item[0] if item else None

    async def set(self, key: str, value: str, ttl_s: int) -> None:
        self._data[key] = (value, time.monotonic() + ttl_s)

    async def set_if_absent(self, key: str, value: str, ttl_s: int) -> bool:
        async with self._lock:
            if self._live(key) is not None:
                return False
            self._data[key] = (value, time.monotonic() + ttl_s)
            return True

    async def incr(self, key: str, ttl_s: int) -> int:
        async with self._lock:
            item = self._live(key)
            if item is None:
                self._data[key] = ("1", time.monotonic() + ttl_s)
                return 1
            value = int(item[0]) + 1
            self._data[key] = (str(value), item[1])
            return value

    async def ttl(self, key: str) -> int:
        item = self._live(key)
        return max(0, int(item[1] - time.monotonic())) if item else 0

    async def delete(self, *keys: str) -> None:
        for k in keys:
            self._data.pop(k, None)

    async def close(self) -> None:
        self._data.clear()


class RedisKV:
    def __init__(self, url: str) -> None:
        from redis import asyncio as aioredis

        self._r = aioredis.from_url(url, decode_responses=True)

    async def get(self, key: str) -> str | None:
        return await self._r.get(key)

    async def set(self, key: str, value: str, ttl_s: int) -> None:
        await self._r.set(key, value, ex=ttl_s)

    async def set_if_absent(self, key: str, value: str, ttl_s: int) -> bool:
        return bool(await self._r.set(key, value, ex=ttl_s, nx=True))

    async def incr(self, key: str, ttl_s: int) -> int:
        async with self._r.pipeline(transaction=True) as p:
            p.incr(key)
            p.expire(key, ttl_s, nx=True)
            value, _ = await p.execute()
        return int(value)

    async def ttl(self, key: str) -> int:
        return max(0, int(await self._r.ttl(key)))

    async def delete(self, *keys: str) -> None:
        if keys:
            await self._r.delete(*keys)

    async def close(self) -> None:
        await self._r.aclose()
