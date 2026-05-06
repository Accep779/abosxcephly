import { PrismaClient } from '@prisma/client';
import { Redis } from 'ioredis';
import type { PolicyLoader, PolicyRecord, GateConfig } from '../../../../shared/ts/policy-engine';

export class PlatformPolicyLoader implements PolicyLoader {
  constructor(
    private readonly prisma: PrismaClient,
    private readonly redis: Redis,
    private readonly prefix: string = 'policy',
    private readonly cacheTtlSeconds: number = 60
  ) {}

  /**
   * Load the foundational policy record for a tenant.
   * If parameter-level blocks exist, they are integrated seamlessly.
   */
  async loadPolicy(tenantId: string): Promise<PolicyRecord> {
    const cached = await this.redis.get(`${this.prefix}:${tenantId}`);
    if (cached) {
      return JSON.parse(cached) as PolicyRecord;
    }

    const record = await this.prisma.tenant_policy.findUnique({
      where: { tenantId }
    });

    if (!record) {
      return { allowedTools: [], blockedTools: [] };
    }

    const policy: PolicyRecord = {
      allowedTools: record.allowed_tools as string[] ?? [],
      blockedTools: record.blocked_tools as string[] ?? [],
      // parameter-level blocks can be constructed based on database tables or JSON fields.
    };

    if (record.parameter_blocks) {
      policy.parameterBlocks = record.parameter_blocks as any;
    }

    await this.redis.set(
      `${this.prefix}:${tenantId}`,
      JSON.stringify(policy),
      'EX',
      this.cacheTtlSeconds
    );
    return policy;
  }

  /**
   * Load specific gate configuration for a tool.
   */
  async loadGateConfig(gateKey: string): Promise<GateConfig | null> {
    const [tenantId, toolName] = gateKey.split(':');
    const cached = await this.redis.get(`${this.prefix}:gate:${gateKey}`);
    if (cached) {
      return JSON.parse(cached) as GateConfig;
    }

    const gate = await this.prisma.gates.findFirst({
      where: {
        tenant_id: tenantId,
        gate_type: toolName,
        status: 'active'
      }
    });

    if (!gate) return null;

    const config: GateConfig = {
      gateId: gate.id,
      behavior: gate.gate_level as ('always' | 'conditional'),
      reason: gate.action_description || 'Manual approval required',
    };

    await this.redis.set(
      `${this.prefix}:gate:${gateKey}`,
      JSON.stringify(config),
      'EX',
      this.cacheTtlSeconds
    );
    return config;
  }

  /**
   * Evaluates if a tool invocation breaches a parameter-level block.
   */
  evaluateParameterBlocks(toolName: string, parameters: Record<string, any>, policy: PolicyRecord): boolean {
    if (!policy.parameterBlocks || !policy.parameterBlocks[toolName]) {
      return false; // No blocks
    }

    const toolBlocks = policy.parameterBlocks[toolName];
    for (const rule of toolBlocks) {
      if (rule.field && parameters[rule.field]) {
        if (rule.matches && rule.matches.includes(parameters[rule.field])) {
          return true; // Match found -> parameter block active
        }
      }
    }
    return false;
  }
}
