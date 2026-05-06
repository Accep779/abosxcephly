/**
 * @module @platform/shared-ts/policy-engine
 *
 * Evaluates tool calls against per-tenant policies before execution.
 *
 * FIXES APPLIED:
 * - Single Redis cache (removed in-memory Map for consistency)
 * - Redis Streams instead of Pub/Sub for cache invalidation
 *   (avoids connection-per-instance explosion under high scale)
 *
 * Redis Streams approach:
 * - One dedicated invalidation subscriber reads from stream
 * - All PolicyEngine instances XREAD from the same stream
 * - No fan-out connection problem
 */

import { Redis } from 'ioredis';
import type { PolicyLoader, PolicyRecord, GateConfig, PolicyDecision } from './interfaces';
import type { PolicyEngineConfig } from './types';
import { RiskLevel } from './types';

export { RiskLevel } from './types';
export type { PolicyLoader, PolicyRecord, GateConfig, PolicyDecision } from './interfaces';
export type { PolicyEngineConfig } from './types';

export class PolicyEngine {
  private redis: Redis;
  private readonly loader: PolicyLoader;
  private readonly prefix: string;
  private readonly cacheTtlSeconds: number;
  private readonly streamKey: string;
  private readonly consumerGroup: string;
  private readonly instanceId: string;
  private invalidationListener: Redis | null = null;
  private isListening = false;

  constructor(config: PolicyEngineConfig) {
    this.loader = config.loader;
    this.redis = config.redis;
    this.prefix = config.cachePrefix ?? 'policy';
    this.cacheTtlSeconds = config.cacheTtlSeconds ?? 60;
    this.streamKey = `${this.prefix}:invalidation:stream`;
    this.consumerGroup = `${this.prefix}:consumer-group`;
    this.instanceId = `instance-${Date.now()}-${Math.random().toString(36).substring(2, 8)}`;

    this.setupStreamConsumer();
  }

  /**
   * Set up Redis Stream consumer for cross-instance cache invalidation.
   * Uses XREADGROUP instead of Pub/Sub to avoid connection-per-instance problem.
   */
  private async setupStreamConsumer(): Promise<void> {
    try {
      await this.redis.xgroup('CREATE', this.streamKey, this.consumerGroup, '0', 'MKSTREAM');
    } catch (err: any) {
      if (!err.message?.includes('BUSYGROUP')) {
        console.warn('[PolicyEngine] Could not create consumer group:', err.message);
      }
    }

    this.invalidationListener = this.redis.duplicate();
    this.isListening = true;
    this.listenForInvalidations();
  }

  private async listenForInvalidations(): Promise<void> {
    if (!this.invalidationListener || !this.isListening) return;

    try {
      const results = await this.invalidationListener.xreadgroup(
        'GROUP', this.consumerGroup, this.instanceId,
        'COUNT', 10,
        'BLOCK', 2000,
        'STREAMS', this.streamKey, '>'
      );

      if (results) {
        for (const [_stream, messages] of results) {
          for (const [id, fields] of messages) {
            const tenantId = fields[1];
            if (tenantId) {
              await this.redis.del(`${this.prefix}:${tenantId}`);
            }
            await this.invalidationListener.xack(this.streamKey, this.consumerGroup, id);
          }
        }
      }
    } catch (err) {
      console.warn('[PolicyEngine] Stream read error:', err);
    }

    if (this.isListening) {
      setImmediate(() => this.listenForInvalidations());
    }
  }

  /**
   * Publish a cache invalidation event to the Redis Stream.
   * Call this when admin updates a policy.
   */
  async invalidateCache(tenantId: string): Promise<void> {
    await this.redis.xadd(this.streamKey, '*', 'tenantId', tenantId);
    await this.redis.del(`${this.prefix}:${tenantId}`);
  }

  /**
   * Evaluate a tool call BEFORE it executes.
   */
  async evaluate(
    tenantId: string,
    toolName: string,
    riskLevel: RiskLevel | string = RiskLevel.MEDIUM,
  ): Promise<PolicyDecision> {
    const policy = await this.getPolicy(tenantId);

    if (policy.blockedTools?.includes(toolName)) {
      return { action: 'deny', reason: 'tool_blocked_by_policy', riskLevel: RiskLevel.HIGH };
    }

    if (policy.allowedTools?.length > 0 && !policy.allowedTools.includes(toolName)) {
      return { action: 'deny', reason: 'tool_not_in_allowlist', riskLevel: RiskLevel.MEDIUM };
    }

    const gateConfig = await this.loader.loadGateConfig(`${tenantId}:${toolName}`);

    if (
      (gateConfig && gateConfig.behavior === 'always') ||
      riskLevel === RiskLevel.HIGH ||
      riskLevel === RiskLevel.CRITICAL
    ) {
      return {
        action: 'gate',
        reason: gateConfig?.reason ?? 'Tool execution requires manual approval per policy.',
        gateId: gateConfig?.gateId,
        riskLevel: riskLevel as string,
      };
    }

    return { action: 'execute', reason: 'allowed', riskLevel: riskLevel as string };
  }

  private async getPolicy(tenantId: string): Promise<PolicyRecord> {
    const redisKey = `${this.prefix}:${tenantId}`;
    const cached = await this.redis.get(redisKey);

    if (cached) {
      return JSON.parse(cached) as PolicyRecord;
    }

    const policy = await this.loader.loadPolicy(tenantId, '*');
    const result: PolicyRecord = policy ?? {
      allowedTools: [],
      blockedTools: [],
      privacyLevel: 'standard',
      localOnlyFields: [],
    };

    await this.redis.set(redisKey, JSON.stringify(result), 'EX', this.cacheTtlSeconds);

    return result;
  }

  /**
   * Graceful shutdown.
   */
  async close(): Promise<void> {
    this.isListening = false;
    if (this.invalidationListener) {
      await this.invalidationListener.quit();
      this.invalidationListener = null;
    }
  }
}
