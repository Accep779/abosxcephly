# PolicyEngine

Evaluates tool calls against per-tenant security policies before execution, guaranteeing that blocked tools never run and high-risk tools require manual approval.

## Constructor

```typescript
import { PolicyEngine, PolicyEngineConfig } from '@platform/shared-ts/policy-engine';

const config: PolicyEngineConfig = {
  loader: myPolicyLoader,   // implements PolicyLoader interface
  redis: redisInstance,
  cachePrefix: 'policy',     // optional
  cacheTtlSeconds: 60,       // optional
};

const engine = new PolicyEngine(config);
```

## Implementing a PolicyLoader

```typescript
import type { PolicyLoader, PolicyRecord, GateConfig } from '@platform/shared-ts/policy-engine';

class PrismaPolicyLoader implements PolicyLoader {
  async loadPolicy(tenantId: string, toolName: string): Promise<PolicyRecord | null> {
    return await prisma.tenant_policy.findUnique({ where: { tenantId } });
  }

  async loadGateConfig(gateId: string): Promise<GateConfig | null> {
    const [tenantId, toolName] = gateId.split(':');
    return await prisma.gate_config.findUnique({
      where: { tenant_id_tool_name: { tenant_id: tenantId, tool_name: toolName } },
    });
  }
}
```

## Example

```typescript
const decision = await engine.evaluate('tenant-123', 'send_email', 'HIGH');

if (decision.action === 'deny') {
  console.log(`Blocked: ${decision.reason}`);
} else if (decision.action === 'gate') {
  console.log(`Needs approval: ${decision.reason}`);
} else {
  await toolRegistry.execute('send_email', params, ctx);
}
```
