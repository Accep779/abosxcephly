# multichannel-agent

Demonstrates `ChannelRouter` normalising Telegram messages, webhooks, and webchat into a unified `AgentContext` that the same `AgentBrain` can process without channel-specific branching.

**What it shows:**
- Defining `ChannelAdapter` objects with a `normalise()` method
- Registering multiple adapters with `ChannelRouter`
- `router.route()` converting any channel payload to `AgentContext`
- Passing the normalised context to `AgentBrain.run()` as runtime context

**To run:**
```bash
npm install
ANTHROPIC_API_KEY=sk-... npx tsx index.ts
```

**Key takeaway:** Channel routing happens before your prompt logic. By the time a message reaches `AgentBrain`, it no longer matters whether it came from Telegram, a webhook, or webchat — the `AgentContext` shape is identical. Adding a new channel is a single adapter registration, not a branch in your business logic.
