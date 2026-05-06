/**
 * @module @platform/shared-ts/policy-engine
 * Types for the PolicyEngine.
 */

import type { PolicyLoader } from './interfaces';
import type { Redis } from 'ioredis';

/** Risk severity levels used across the platform. */
export enum RiskLevel {
  LOW = 'LOW',
  MEDIUM = 'MEDIUM',
  HIGH = 'HIGH',
  CRITICAL = 'CRITICAL',
}

/** Constructor configuration for the PolicyEngine. */
export interface PolicyEngineConfig {
  /** Injected storage adapter for loading policies. */
  loader: PolicyLoader;
  /** Redis instance for caching and pub/sub invalidation. */
  redis: Redis;
  /** Prefix for Redis cache keys. @default 'policy' */
  cachePrefix?: string;
  /** Cache TTL in seconds. @default 60 */
  cacheTtlSeconds?: number;
}
