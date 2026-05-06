/**
 * @module @platform/shared-ts/session-lane
 *
 * Per-key serialisation queue with distributed Redis locking.
 * Prevents race conditions when multiple requests target the same logical key.
 */

import { Redis } from 'ioredis';
import type { LaneConfig, LaneMetrics, LaneTask } from './types';

export type { LaneConfig, LaneMetrics, LaneTask } from './types';

/* ── internal helpers ────────────────────────────────────────────────── */

interface TaskEntry<T> {
  task: LaneTask<T>;
  resolve: (value: T) => void;
  reject: (error: Error) => void;
  enqueuedAt: number;
}

interface LockState {
  key: string;
  lockKey: string;
  lockToken: string;
  acquiredAt: number;
}

/* ── SessionLaneQueue ────────────────────────────────────────────────── */

export class SessionLaneQueue {
  private queues: Map<string, TaskEntry<unknown>[]> = new Map();
  private processing: Map<string, Promise<void>> = new Map();
  private activeLocks: Map<string, LockState> = new Map();

  private readonly defaultTtlMs: number;
  private readonly stallTimeoutMs: number;
  private readonly maxLockWaitMs: number;
  private readonly lockRetryIntervalMs: number;

  constructor(
    private redis: Redis,
    config: LaneConfig = {},
  ) {
    this.defaultTtlMs = config.defaultTtlMs ?? 30_000;
    this.stallTimeoutMs = config.stallTimeoutMs ?? 30_000;
    this.maxLockWaitMs = config.maxLockWaitMs ?? 10_000;
    this.lockRetryIntervalMs = config.lockRetryIntervalMs ?? 50;
  }

  /* ── public API ──────────────────────────────────────────────────── */

  /**
   * Enqueue a task for serialised execution within the given key.
   *
   * If no other task is currently running for `key`, the task starts
   * immediately; otherwise it waits in a FIFO queue.
   *
   * If the task does not resolve within `stallTimeoutMs` it is rejected
   * to prevent memory leaks.
   */
  async enqueue<T>(key: string, task: LaneTask<T>): Promise<T> {
    return new Promise<T>((resolve, reject) => {
      const entry: TaskEntry<T> = {
        task,
        resolve: resolve as (value: unknown) => void,
        reject,
        enqueuedAt: Date.now(),
      };

      let queue = this.queues.get(key);
      if (!queue) {
        queue = [];
        this.queues.set(key, queue);
      }

      queue.push(entry as TaskEntry<unknown>);

      if (!this.processing.has(key)) {
        this.pump(key).catch((error) => {
          console.error(`[SessionLaneQueue] Unexpected pump error for lane ${key}:`, error);
        });
      }
    });
  }

  /** Returns a snapshot of queue health. */
  getMetrics(): LaneMetrics {
    let depth = 0;
    for (const q of this.queues.values()) depth += q.length;
    return {
      queueDepth: depth,
      activeLanes: Array.from(this.activeLocks.keys()),
    };
  }

  /** Number of tasks waiting in a specific lane. */
  getQueueLength(key: string): number {
    return this.queues.get(key)?.length ?? 0;
  }

  /** Whether a lane is currently being processed. */
  isProcessing(key: string): boolean {
    return this.processing.has(key);
  }

  /** Whether a lane currently holds a distributed lock. */
  isLocked(key: string): boolean {
    return this.activeLocks.has(key);
  }

  /** Reject all pending tasks and release all locks. */
  async clear(): Promise<void> {
    const error = new Error('Queue cleared');
    for (const queue of this.queues.values()) {
      for (const entry of queue) entry.reject(error);
    }
    this.queues.clear();
    this.processing.clear();
    await Promise.all(
      Array.from(this.activeLocks.values()).map((lock) => this.releaseLock(lock)),
    );
  }

  /* ── internal pump ───────────────────────────────────────────────── */

  private async pump(key: string): Promise<void> {
    const processingPromise = (async () => {
      while (true) {
        const lock = await this.acquireLock(key);
        if (!lock) {
          await this.sleep(this.lockRetryIntervalMs);
          continue;
        }

        try {
          const queue = this.queues.get(key);
          const entry = queue?.shift();
          if (!entry) {
            this.queues.delete(key);
            break;
          }

          try {
            const result = await this.withStallGuard(entry.task);
            entry.resolve(result);
          } catch (error) {
            const err = error instanceof Error ? error : new Error(String(error));
            entry.reject(err);
          }
        } finally {
          await this.releaseLock(lock);
        }
      }
    })();

    this.processing.set(key, processingPromise);
    try {
      await processingPromise;
    } finally {
      this.processing.delete(key);
    }
  }

  /**
   * Wraps a task with a stall-timeout guard.
   * If the task doesn't resolve within `stallTimeoutMs`, reject it.
   */
  private withStallGuard<T>(task: LaneTask<T>): Promise<T> {
    return new Promise<T>((resolve, reject) => {
      const timer = setTimeout(() => {
        reject(new Error(`Task stalled — exceeded ${this.stallTimeoutMs}ms timeout`));
      }, this.stallTimeoutMs);

      task()
        .then((result) => {
          clearTimeout(timer);
          resolve(result);
        })
        .catch((err) => {
          clearTimeout(timer);
          reject(err);
        });
    });
  }

  /* ── distributed locking ─────────────────────────────────────────── */

  private async acquireLock(key: string): Promise<LockState | null> {
    const lockKey = `lock:${key}`;
    const lockToken = Math.random().toString(36).substring(2, 11);
    const acquired = await this.redis.set(lockKey, lockToken, 'PX', this.defaultTtlMs, 'NX');

    if (acquired === 'OK') {
      const state: LockState = { key, lockKey, lockToken, acquiredAt: Date.now() };
      this.activeLocks.set(key, state);
      return state;
    }
    return null;
  }

  private async releaseLock(lock: LockState): Promise<void> {
    const currentToken = await this.redis.get(lock.lockKey);
    if (currentToken === lock.lockToken) {
      await this.redis.del(lock.lockKey);
    }
    this.activeLocks.delete(lock.key);
  }

  private sleep(ms: number): Promise<void> {
    return new Promise((resolve) => setTimeout(resolve, ms));
  }
}
