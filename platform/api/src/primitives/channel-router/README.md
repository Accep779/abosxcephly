# ChannelRouter

Routes messages from any communication channel through a normalisation layer, producing a unified `NormalizedContext` — adapters are registered dynamically at runtime.

## Constructor

```typescript
import { ChannelRouter, ChannelRegistry } from '@platform/shared-ts/channel-router';

const registry = ChannelRegistry.withDefaults(); // slack, discord, telegram, email, heartbeat, etc.
const router = new ChannelRouter(registry);
```

## Registering a Custom Adapter

```typescript
import type { ChannelAdapter } from '@platform/shared-ts/channel-router';

class WhatsAppAdapter implements ChannelAdapter {
  readonly channelName = 'whatsapp';
  readonly maxResponseLength = 4096;
  normalize(content: string): string {
    return content.replace(/\*/g, '').trim(); // strip bold markdown
  }
}

registry.register(new WhatsAppAdapter());
```

## Usage Example

```typescript
const ctx = router.route({
  channel: 'slack',
  userId: 'U12345',
  tenantId: 'tenant-1',
  content: 'Hey <@U99999> can you help?',
});

// ctx.content === "can you help?"
// ctx.isHeartbeat === false

// After getting a brain response, truncate for the channel
const truncated = router.postprocess(longResponse, 'discord'); // max 2000 chars
```
