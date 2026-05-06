"""
Idempotency Middleware.

Prevents duplicate operations by caching results keyed by a client-provided
idempotency key. All storage access is through the injected CacheBackend protocol.
"""

from __future__ import annotations

import hashlib
import json
import logging
from typing import Any, Callable, Optional, Protocol, runtime_checkable

logger = logging.getLogger(__name__)


@runtime_checkable
class CacheBackend(Protocol):
    """
    Injection interface for cache storage.
    Implement this for Redis, Memcached, in-memory, etc.
    """
    def get(self, key: str) -> Optional[str]: ...
    def setex(self, key: str, ttl_seconds: int, value: str) -> None: ...
    def delete(self, key: str) -> int: ...
    def exists(self, key: str) -> int: ...


class IdempotencyConfig:
    """Configuration for the idempotency middleware."""
    def __init__(
        self,
        ttl_seconds: int = 86400,
        key_header: str = "Idempotency-Key",
        store_response_body: bool = True,
        key_prefix: str = "idempotency",
    ):
        self.ttl_seconds = ttl_seconds
        self.key_header = key_header
        self.store_response_body = store_response_body
        self.key_prefix = key_prefix


class IdempotencyError(Exception):
    """Raised for idempotency-related issues."""
    pass


class IdempotencyMiddleware:
    """
    Cache-backed idempotency for critical API operations.

    Features:
    - Caches operation results by idempotency key
    - Configurable TTL
    - Injectable cache backend (Redis, Memcached, in-memory)
    - Configurable key format

    Example:
        cache = MyRedisBackend()
        middleware = IdempotencyMiddleware(cache, IdempotencyConfig(ttl_seconds=3600))

        result = await middleware.ensure_idempotent(
            key="uuid-from-client",
            scope="tenant-123",
            endpoint="/api/approve",
            handler=my_handler,
            args=(entity_id,),
        )
    """

    def __init__(
        self,
        cache: CacheBackend,
        config: Optional[IdempotencyConfig] = None,
    ):
        self.cache = cache
        self.config = config or IdempotencyConfig()

    async def ensure_idempotent(
        self,
        key: str,
        scope: str,
        endpoint: str,
        handler: Callable,
        *args: Any,
        **kwargs: Any,
    ) -> Any:
        """
        Execute handler with idempotency protection.

        Args:
            key: Client-provided idempotency key (UUID recommended)
            scope: Scoping identifier (e.g. tenant_id)
            endpoint: API endpoint being called
            handler: Async function to execute
            *args, **kwargs: Arguments for handler

        Returns:
            Result from handler (or cached result if duplicate)
        """
        if not key:
            raise IdempotencyError(
                f"{self.config.key_header} header is required for this operation"
            )

        cache_key = self._build_cache_key(key, scope, endpoint)

        # Check for existing result
        cached_result = self.cache.get(cache_key)
        if cached_result:
            logger.info(f"Idempotency cache hit for key {key[:8]}... — returning cached result")
            return json.loads(cached_result)

        # Execute operation
        try:
            result = await handler(*args, **kwargs)

            # Cache result
            if self.config.store_response_body:
                self.cache.setex(
                    cache_key,
                    self.config.ttl_seconds,
                    json.dumps(result, default=str),
                )
                logger.debug(f"Idempotency cached result for key {key[:8]}...")

            return result

        except Exception as e:
            # Don't cache errors — allow retry
            logger.error(f"Idempotency handler failed: {e}")
            raise

    def check_key_exists(self, key: str, scope: str, endpoint: str) -> bool:
        """Check if an idempotency key has already been used."""
        cache_key = self._build_cache_key(key, scope, endpoint)
        return self.cache.exists(cache_key) > 0

    def invalidate_key(self, key: str, scope: str, endpoint: str) -> bool:
        """Invalidate a cached key (for rollbacks). Use sparingly."""
        cache_key = self._build_cache_key(key, scope, endpoint)
        deleted = self.cache.delete(cache_key)
        if deleted:
            logger.info(f"Invalidated idempotency key {key[:8]}...")
        return deleted > 0

    def _build_cache_key(self, key: str, scope: str, endpoint: str) -> str:
        """Build unique cache key. Format: {prefix}:{scope}:{endpoint_hash}:{key}"""
        endpoint_hash = hashlib.sha256(endpoint.encode()).hexdigest()[:8]
        return f"{self.config.key_prefix}:{scope}:{endpoint_hash}:{key}"
