# PHASE 3 — Open Framework (`@agentic-core/engine`)

> **Prerequisite:** Phase 2 complete and stable. At least one paying tenant has been running for 30 days without a data correctness incident. Do not start this phase until the platform is proven in production.
>
> **Claude Code instructions:** This phase packages the `/shared/` primitives as a public framework. You are not building new functionality — everything in this phase already exists in `/shared/`. Your job is packaging, documentation, and the developer experience layer that makes the framework usable by someone who has never seen this codebase.
>
> **What this produces:** `@agentic-core/engine` (npm) and `agentic-core` (PyPI) — the only open framework that combines durable workflow execution, serialised agent context, and sovereign policy gating in a single package.

---

## Package structure to create

```
/packages/
  /agentic-core-ts/          — TypeScript/Node.js package → publishes as @agentic-core/engine
    /src/
      index.ts               — public API surface (re-exports from /shared/ts/)
      /adapters/
        openai.ts            — built-in OpenAI LLMProvider adapter
        anthropic.ts         — built-in Anthropic LLMProvider adapter
    package.json
    tsconfig.json
    README.md
    CHANGELOG.md

  /agentic-core-py/          — Python package → publishes as agentic-core on PyPI
    /agentic_core/
      __init__.py            — public API surface (re-exports from /shared/py/)
      /adapters/
        anthropic.py         — built-in Anthropic LLMClient adapter
        openai.py            — built-in OpenAI LLMClient adapter
        redis_telemetry.py   — built-in Redis-backed TelemetryStore
    pyproject.toml
    README.md
    CHANGELOG.md
```

---

## BUILD 1 — Public API surface

The framework's public API must be minimal. A developer should be able to build a working agent in under 20 lines.

**TypeScript target:**

```typescript
import { AgentBrain, ToolRegistry, PolicyEngine, SessionLane } from '@agentic-core/engine';
import { AnthropicAdapter } from '@agentic-core/engine/adapters';

const tools = new ToolRegistry();
tools.register({ name: 'search', riskLevel: 'LOW', schema: z.object({ query: z.string() }), execute: async ({ query }) => search(query) });

const brain = new AgentBrain({
  provider: new AnthropicAdapter(process.env.ANTHROPIC_API_KEY),
  toolRegistry: tools,
  maxIterations: 10,
});

const result = await brain.run({ messages: [{ role: 'user', content: 'Find recent news about AI' }] });
```

**Python target:**

```python
from agentic_core import BaseSpecialistAgent, AuditConfig, ThresholdService
from agentic_core.adapters import AnthropicAdapter

agent = BaseSpecialistAgent(
    config=AuditConfig(agent_name='analyst', system_prompt='You are a financial analyst...'),
    llm_client=AnthropicAdapter(api_key=os.environ['ANTHROPIC_API_KEY'])
)

finding = await agent.run(context={'entity_id': '123', 'payload': {...}})
```

**What to expose in the public API:**
- TypeScript: `AgentBrain`, `ToolRegistry`, `PolicyEngine`, `SessionLane`, `ChannelRouter`, `PrivacyRouter` — plus all interfaces and types
- Python: `BaseSpecialistAgent`, `ThresholdService`, `SkillEngine`, `BaseWorkflow`, `run_cross_examination` — plus all protocols and dataclasses
- Do NOT expose internal implementation details: `PrismaBackedPolicyLoader`, `AgentThoughtTelemetryStore`, or any domain-specific adapter from `/codebase-a/` or `/codebase-b/`

---

## BUILD 2 — Built-in provider adapters

The framework must ship with working adapters for the two most common LLM providers so developers don't have to implement the protocol themselves to get started.

**TypeScript (`/packages/agentic-core-ts/src/adapters/`):**
- `AnthropicAdapter` — wraps `@anthropic-ai/sdk`, maps to `LLMProvider` interface
- `OpenAIAdapter` — wraps `openai` SDK, maps to `LLMProvider` interface
- Both accept `{ apiKey: string; model?: string; timeout?: number }` in constructor

**Python (`/packages/agentic-core-py/agentic_core/adapters/`):**
- `AnthropicAdapter` — wraps `anthropic` SDK, implements `LLMClient` protocol
- `OpenAIAdapter` — wraps `openai` SDK, implements `LLMClient` protocol
- `RedisTelemetryStore` — implements `TelemetryStore` protocol backed by `redis.asyncio`

All adapters should be optional dependencies (not in the core `dependencies` list — in `extras_require` / `optional-dependencies`) so users who only need specific providers don't pull in unnecessary SDKs.

---

## BUILD 3 — Documentation site

**What to write (in `/packages/agentic-core-ts/README.md` and `/packages/agentic-core-py/README.md`):**

Each README must contain exactly these sections in this order:

1. **One-paragraph description** — what the framework is, what problem it solves, what makes it different from LangChain / Temporal / vanilla LLM SDKs
2. **Install** — one command
3. **Quickstart** — a complete working example, under 30 lines, that runs without any configuration beyond an API key
4. **Core concepts** — one paragraph each on: `AgentBrain` / `BaseSpecialistAgent`, `ToolRegistry`, `PolicyEngine`, `SessionLane` / serialisation, durable workflows (link to Temporal docs). No walls of text — link to deeper docs for each concept.
5. **Adapters** — table of built-in adapters and how to implement a custom one (the interface signature + a 10-line example)
6. **When to use this** — honest description of the use cases this is well-suited for and the ones it is not (single-turn chatbots, simple RAG, anything that doesn't need durable execution or policy gating)
7. **Licence**

**Do not write:**
- Feature comparison tables with competitors
- Marketing language
- Roadmap or coming-soon sections

---

## BUILD 4 — Example applications

Create `/packages/agentic-core-ts/examples/` and `/packages/agentic-core-py/examples/` with:

**TypeScript examples:**
- `simple-agent/` — minimal `AgentBrain` with two tools, no policy engine, no serialisation. Shows the absolute floor of what you need to get started.
- `policy-gated-agent/` — same agent but with `PolicyEngine` wired in. Demonstrates a `gate` decision pausing the loop and resuming after mock human approval.
- `multichannel-agent/` — `ChannelRouter` normalising a fake Telegram message and a fake webhook into the same `AgentContext`. Shows the omnichannel pattern.

**Python examples:**
- `simple-audit/` — two `BaseSpecialistAgent` instances running `run_cross_examination()` on a fake document. Prints `CrossExaminationResult`.
- `threshold-demo/` — `ThresholdService` simulating 15 human decisions and showing how the threshold adapts. Uses `RedisTelemetryStore` with a local Redis.
- `durable-workflow/` — a minimal `BaseWorkflow` subclass with three activities and one human checkpoint, running on a local Temporal dev server.

Each example must: run with a single command, have a `README.md` explaining what it demonstrates, and use only the public API surface (no imports from `/shared/` directly).

---

## BUILD 5 — Versioning and release pipeline

**What to set up:**

- Semantic versioning from the start: `0.1.0` for the initial release
- Both packages must share version numbers — a `0.1.0` release means `@agentic-core/engine@0.1.0` and `agentic-core==0.1.0` are released simultaneously
- GitHub Actions workflow: on tag push `v*.*.*` → run tests → build → publish to npm and PyPI
- A `CHANGELOG.md` template: each release entry must contain `Added`, `Changed`, `Fixed`, `Breaking` sections. Empty sections are omitted.
- Add a `BREAKING CHANGE` label to any PR that modifies a public interface — the release pipeline should require this label to be explicitly set before a major version bump

**Backwards compatibility policy to document:**
- Minor versions: new public API additions only, no removals
- Patch versions: bug fixes only
- Major versions: any breaking change to a public interface. Deprecations must be announced one minor version before removal.

---

## Phase 3 completion checklist

- [ ] `npm install @agentic-core/engine` works from a fresh directory and the quickstart example runs
- [ ] `pip install agentic-core` works from a fresh virtualenv and the quickstart example runs
- [ ] All three TypeScript examples and all three Python examples run without error
- [ ] README for both packages reviewed by someone who has not seen this codebase — they can complete the quickstart in under 10 minutes
- [ ] Release pipeline publishes both packages on tag push
- [ ] The framework contains zero imports from `/codebase-a/` or `/codebase-b/`
- [ ] `@agentic-core/engine` has zero required dependencies beyond `ioredis` and `zod` (all LLM SDKs are optional)

---

*Phase 3 of 4. Output: a public open-source framework. The `/shared/` primitives are now a product in their own right.*
*Next: `PHASE_4_SCALE.md`*
