# ToolRegistry

Generic tool registry that lets you register, execute, and introspect available tools — `execute()` never throws; errors are always surfaced in the result shape.

## Constructor

```typescript
import { ToolRegistry } from '@platform/shared-ts/tool-registry';

const registry = new ToolRegistry({ validateInput: true });
```

## `register(tool)` / `execute(name, input, ctx)` / `listTools()`

```typescript
import { RiskLevel } from '@platform/shared-ts/policy-engine';

registry.register({
  name: 'send_email',
  description: 'Send an email to a customer',
  inputSchema: { type: 'object', properties: { to: { type: 'string' } } },
  riskLevel: RiskLevel.MEDIUM,
  execute: async (input, ctx) => {
    return await emailService.send(input.to, 'Hello!');
  },
});

const result = await registry.execute('send_email', { to: 'user@example.com' }, { tenantId: 't1' });
// { success: true, output: ..., durationMs: 42 }

const tools = registry.listTools();
// [{ name: 'send_email', riskLevel: 'MEDIUM', description: 'Send an email...' }]
```
