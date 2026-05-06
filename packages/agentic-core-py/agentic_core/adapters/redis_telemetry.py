"""
Redis-backed TelemetryStore implementation.

Implements the TelemetryStore protocol using Redis for storing
human approval decisions used by ThresholdService.

Usage:
    from agentic_core.adapters import RedisTelemetryStore

    store = RedisTelemetryStore(redis_url="redis://localhost:6379")
    service = ThresholdService(store)
"""

from __future__ import annotations

import json
from typing import List, Optional

try:
    import redis.asyncio as redis
except ImportError:
    raise ImportError(
        "redis is not installed. Install it with: pip install agentic-core[redis]"
    )

from agentic_core.autonomy_threshold.types import TelemetryStore


class RedisTelemetryStore(TelemetryStore):
    def __init__(
        self,
        redis_url: str = "redis://localhost:6379",
        key_prefix: str = "agentic:threshold:",
        ttl_seconds: int = 86400 * 30,
    ) -> None:
        self._redis_url = redis_url
        self._prefix = key_prefix
        self._ttl = ttl_seconds
        self._client: Optional[redis.Redis] = None

    async def _get_client(self) -> redis.Redis:
        if self._client is None:
            self._client = redis.from_url(self._redis_url, decode_responses=True)
        return self._client

    async def get_approved_scores(self, tenant_id: str, limit: int) -> List[float]:
        client = await self._get_client()
        key = f"{self._prefix}{tenant_id}:approved"
        scores_raw = await client.lrange(key, 0, limit - 1)
        return [float(s) for s in scores_raw]

    async def record_decision(
        self, tenant_id: str, score: float, approved: bool
    ) -> None:
        client = await self._get_client()
        key = (
            f"{self._prefix}{tenant_id}:approved"
            if approved
            else f"{self._prefix}{tenant_id}:rejected"
        )
        await client.rpush(key, str(score))
        await client.expire(key, self._ttl)

    async def close(self) -> None:
        if self._client:
            await self._client.close()
            self._client = None
