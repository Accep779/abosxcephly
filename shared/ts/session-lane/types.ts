/**
 * @module @platform/shared-ts/session-lane
 * Types for the SessionLaneQueue — a per-key serialisation queue with
 * distributed Redis locking.
 */

/** Configuration for a SessionLaneQueue instance. */
export interface LaneConfig {
  /** Default lock timeout in milliseconds. @default 30000 */
  defaultTtlMs?: number;
  /** Maximum time (ms) a queued task may run before it is rejected. @default 30000 */
  stallTimeoutMs?: number;
  /** Maximum time (ms) to wait when acquiring a lock. @default 10000 */
  maxLockWaitMs?: number;
  /** Interval (ms) between lock-acquisition retries. @default 50 */
  lockRetryIntervalMs?: number;
}

/** Snapshot of queue health, returned by `getMetrics()`. */
export interface LaneMetrics {
  /** Total number of tasks currently waiting across all lanes. */
  queueDepth: number;
  /** Keys of lanes that currently hold a distributed lock. */
  activeLanes: string[];
}

/** A generic async task that the queue will execute. */
export type LaneTask<T> = () => Promise<T>;
