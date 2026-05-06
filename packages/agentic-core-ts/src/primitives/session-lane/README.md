# SessionLaneQueue

Per-key serialisation queue backed by Redis distributed locking that prevents race conditions when multiple concurrent requests target the same logical resource.

## Constructor

```typescript
import { Redis } from 'ioredis';
import { SessionLaneQueue, LaneConfig } from '@platform/shared-ts/session-lane';

const config: LaneConfig = {
  defaultTtlMs: 30_000,      // lock auto-expiry
  stallTimeoutMs: 30_000,     // reject stalled tasks
  maxLockWaitMs: 10_000,      // max wait to acquire lock
  lockRetryIntervalMs: 50,    // retry interval
};

const queue = new SessionLaneQueue(redis, config);
```

## `enqueue<T>(key: string, task: () => Promise<T>): Promise<T>`

Enqueues a task for serialised execution under the given key. Returns the task's result.

## Usage Example

```typescript
const redis = new Redis();
const queue = new SessionLaneQueue(redis, { stallTimeoutMs: 15_000 });

// All requests for the same user are processed one-at-a-time
const result = await queue.enqueue('user:42', async () => {
  return await processUserRequest(42);
});

// Check queue health
const metrics = queue.getMetrics();
// { queueDepth: 3, activeLanes: ['user:42', 'user:99'] }
```
