# Idempotency Middleware

Prevents duplicate API operations by caching results keyed by a client-provided idempotency key — uses an injectable `CacheBackend` protocol for Redis, Memcached, or in-memory storage.

## Constructor

```python
from shared.py.idempotency.middleware import IdempotencyMiddleware, IdempotencyConfig

middleware = IdempotencyMiddleware(
    cache=my_redis_backend,  # implements CacheBackend protocol
    config=IdempotencyConfig(
        ttl_seconds=86400,
        key_header="Idempotency-Key",
        store_response_body=True,
    ),
)
```

## Implementing CacheBackend

```python
from shared.py.idempotency.middleware import CacheBackend
import redis

class RedisCacheBackend:
    def __init__(self):
        self.r = redis.Redis()

    def get(self, key): return self.r.get(key)
    def setex(self, key, ttl, value): self.r.setex(key, ttl, value)
    def delete(self, key): return self.r.delete(key)
    def exists(self, key): return self.r.exists(key)
```

## Usage

```python
result = await middleware.ensure_idempotent(
    key="550e8400-e29b-41d4-a716-446655440000",
    scope="tenant-123",
    endpoint="/api/entity/approve",
    handler=approve_entity,
    entity_id="abc-123",
)
```
