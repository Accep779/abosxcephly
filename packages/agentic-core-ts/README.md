# @agentic-core/engine

**Durable workflow execution, serialised agent context, and sovereign policy gating — open framework.**

agentic-core is the only open framework that combines durable workflow execution (via Temporal), serialised agent state, and policy-based access control in a single package. Unlike LangChain (which is primarily a prompting library) or Temporal (which is a workflow engine without agent primitives), agentic-core gives you an LLM-driven agent loop that can pause for human approval, route across communication channels, and resume exactly where it left off.

Use this when you need an agent that:
- Makes real-world decisions requiring human oversight (approvals, compliance gates)
- Runs multi-step workflows that must survive process restarts
- Handles concurrent requests to the same entity (deals, cases, documents)
- Routes intents across multiple channels (web, mobile, webhooks) uniformly

Do **not** use this for simple single-turn chatbots, basic RAG pipelines, or anything that does not need durable execution or policy gating.

---

## Install

```bash
npm install @agentic-core/engine
```

For production use with Anthropic or OpenAI:

```bash
npm install @agentic-core/engine @anthropic-ai/sdk
# or
npm install @agentic-core/engine openai
```

The core package requires only `ioredis` and `zod` as dependencies. All LLM SDKs are optional.

---

## Quickstart

```typescript
import { AgentBrain, ToolRegistry } from '@agentic-core/engine';
import { AnthropicAdapter } from '@agentic-core/engine/adapters';

const tools = new ToolRegistry();
tools.register({
  name: 'search',
  riskLevel: 'LOW',
  description: 'Search the web for information',
  inputSchema: { query: { type: 'string' } },
  execute: async ({ query }) => ({ results: `Result for: ${query}` }),
});

const brain = new AgentBrain({
  provider: new AnthropicAdapter({ apiKey: process.env.ANTHROPIC_API_KEY! }),
  toolRegistry: tools,
  maxIterations: 10,
});

const result = await brain.run(
  'You are a helpful research assistant.',
  [{ role: 'user', content: 'Find recent news about AI agents' }]
);

console.log(result.response);
```

---

## Core concepts

### AgentBrain

The ReAct (Reasoning + Acting) loop that drives the agent. It calls the LLM, routes tool calls, handles policy gates, and emits lifecycle events. The caller owns persistence and session management — `AgentBrain` is stateless between runs.

[Full documentation](docs/agent-brain.md)

### ToolRegistry

Register, introspect, and execute tools. Tools have risk levels (`LOW`, `MEDIUM`, `HIGH`, `CRITICAL`) that inform policy decisions. `execute()` never throws — errors are always returned in `ToolExecutionResult`.

[Full documentation](docs/tool-registry.md)

### PolicyEngine

Evaluates each tool call against per-tenant policies before execution. Supports allowlists, blocklists, and human approval gates. Inject any storage backend via the `PolicyLoader` interface.

[Full documentation](docs/policy-engine.md)

### SessionLane

Distributed locking queue that serialises concurrent access to the same entity (e.g. two agents trying to modify the same deal simultaneously). Uses Redis under the hood with configurable TTLs and stall guards.

[Full documentation](docs/session-lane.md)

### ChannelRouter

Normalises disparate communication channels (webchat, Telegram, webhooks) into a unified `AgentContext` shape. Enables omnichannel agents without channel-specific logic in your prompt handlers.

[Full documentation](docs/channel-router.md)

### PrivacyRouter

PII detection and provider routing. Automatically masks sensitive fields and can route to local models when cloud providers are not permitted. Works as middleware around your LLM calls.

[Full documentation](docs/privacy-router.md)

---

## Adapters

Built-in LLM provider adapters:

| Adapter | Install | Description |
|---------|---------|-------------|
| `AnthropicAdapter` | `npm install @anthropic-ai/sdk` | Claude models via official SDK |
| `OpenAIAdapter` | `npm install openai` | GPT models via official SDK |

### Implementing a custom adapter

Implement the `LLMProvider` interface:

```typescript
import type { CompletionOptions, CompletionResponse } from '@agentic-core/engine';

class MyCustomAdapter {
  readonly model = 'my-model';

  async complete(options: CompletionOptions): Promise<CompletionResponse> {
    // Call your LLM provider here
    const response = await myProvider.chat(options.messages);
    return { content: response.text };
  }

  async isHealthy(): Promise<boolean> {
    return true;
  }
}
```

---

## When to use this

**Good fits:**
- Autonomous agents making real-world business decisions (approvals, compliance, due diligence)
- Multi-step workflows with human checkpoints that must survive restarts
- Systems requiring policy-based access control over agent actions
- Omnichannel agent deployments (web, mobile, messaging platforms)
- Any agent that needs to pause and resume (serialised state)

**Poor fits:**
- Simple single-turn chatbots (use the LLM SDK directly)
- Basic RAG pipelines (use LangChain or similar)
- Any use case not requiring durable execution or policy gating

---

## Licence

Apache 2.0
