# PHASE 0 — Extraction & Shared Primitive Library

> **Claude Code instructions:** Read this file completely before touching any code. Your job in this phase is extraction and generalisation only — no new features, no integration, no wiring between systems. Every task below is scoped to a specific source file and a specific output location. Do not refactor anything outside the listed files.
>
> **Source codebases available at:**
> - `/codebase-a/` — architecture.md system (TypeScript / Node.js)
> - `/codebase-b/` — aBOS PE Engine (Python / Temporal)
>
> **Output target:** `/shared/` — create this folder at the monorepo root. All extracted primitives land here.

---

## Target folder structure to create

```
/shared/
  /ts/
    /session-lane/
      index.ts
      types.ts
      README.md
    /policy-engine/
      index.ts
      types.ts
      interfaces.ts
      README.md
    /tool-registry/
      index.ts
      types.ts
      README.md
    /privacy-router/
      index.ts
      types.ts
      README.md
    /agent-brain/
      index.ts
      types.ts
      README.md
    /channel-router/
      index.ts
      types.ts
      README.md
  /py/
    /temporal-workflow/
      workflow.py
      activities.py
      types.py
      README.md
    /autonomy-threshold/
      threshold.py
      types.py
      README.md
    /skill-registry/
      engine.py
      base.py
      types.py
      README.md
    /audit-agents/
      base_agent.py
      types.py
      README.md
    /shared-models/
      models.py
      README.md
    /idempotency/
      middleware.py
      README.md
```

---

## EXTRACTION BLOCK A — TypeScript primitives from `/codebase-a/`

---

### A1 — SessionLaneQueue

**Source file:** `apps/api/src/agents/SessionLane.ts`

**What to copy:** The entire `SessionLaneQueue` class and its internal queue processing logic.

**What to strip:**
- Remove the `laneId` string formatting that assumes `{tenantId}:{sessionId}` format — replace with a generic `key: string` parameter
- Remove any import or reference to `AgentBrain` or `processMessage`
- Remove any payload shape assumptions about `sessionId` or `maxIterations` — the task function should accept `() => Promise<T>` generically
- Remove hardcoded TTL values — make them a constructor config parameter: `{ defaultTtlMs?: number; stallTimeoutMs?: number }`

**What to add:**
- A `stallTimeoutMs` guard: if a queued promise has not resolved after `stallTimeoutMs` (default 30000ms), reject it and release the lock. This prevents memory leaks on stalled tasks.
- Export a `LaneConfig` interface for constructor options
- Export a `LaneMetrics` interface: `{ queueDepth: number; activeLanes: string[] }` returned by a `getMetrics()` method

**Output:** `/shared/ts/session-lane/index.ts`

**Write a `types.ts`** containing `LaneConfig`, `LaneMetrics`, and the generic `LaneTask<T>` type.

**Write a `README.md`** with: what it does in one sentence, the constructor signature, the `enqueue` signature, and one usage example.

---

### A2 — PolicyEngine

**Source file:** `apps/api/src/agents/PolicyEngine.ts`

**What to copy:** The `PolicyEngine` class, the `evaluate()` method, and the Redis pub/sub invalidation logic.

**What to strip:**
- Remove all `PrismaClient` imports and direct database queries against `tenant_policy` and `gate_config` tables
- Remove hardcoded table name references
- Remove any import from `AgentBrain`

**What to add:**
- A `PolicyLoader` interface that the `PolicyEngine` constructor accepts as a dependency:
  ```typescript
  interface PolicyLoader {
    loadPolicy(tenantId: string, toolName: string): Promise<PolicyRecord | null>;
    loadGateConfig(gateId: string): Promise<GateConfig | null>;
  }
  ```
- The `PolicyEngine` constructor should accept `{ loader: PolicyLoader; redis: Redis; cachePrefix?: string }`
- This means any consuming system can inject its own storage adapter (Prisma, REST API, flat file, Redis-only) without changing the engine itself

**Output:** `/shared/ts/policy-engine/index.ts`

**Write `interfaces.ts`** containing `PolicyLoader`, `PolicyRecord`, `GateConfig`, `PolicyDecision` (`{ action: 'execute' | 'gate' | 'deny'; reason: string; gateId?: string }`).

**Write `types.ts`** containing `PolicyEngineConfig` and `RiskLevel` enum (`LOW | MEDIUM | HIGH | CRITICAL`).

**Write a `README.md`** with: the security guarantee this provides, the constructor signature, how to implement a `PolicyLoader`, and a minimal example.

---

### A3 — ToolRegistry

**Source file:** `apps/api/src/agents/ToolRegistry.ts`

**What to copy:** The `ToolRegistry` class, `register()`, `execute()`, `getSchemas()` methods, and the Zod-to-JSON-schema conversion logic.

**What to strip:**
- Remove the `CephlyTool` interface assumption — replace with a generic `Tool<TInput, TOutput>` interface
- Remove any direct reference to `AgentContext` — replace with a generic `ExecutionContext` type that callers define
- Remove any hardcoded `riskLevel` string values — import from the `RiskLevel` enum you created in A2

**What to add:**
- A `ToolExecutionResult<T>` type: `{ success: boolean; output?: T; error?: string; durationMs: number }`
- Make `execute()` always return `ToolExecutionResult` — never throw. Errors are caught internally and surfaced in the result shape.
- Add `listTools(): Array<{ name: string; riskLevel: RiskLevel; description: string }>` for introspection

**Output:** `/shared/ts/tool-registry/index.ts`

**Write `types.ts`** containing `Tool<TInput, TOutput>`, `ExecutionContext`, `ToolExecutionResult<T>`, `ToolRegistryConfig`.

---

### A4 — PrivacyRouter

**Source file:** Look for the router that handles PII masking and LLM provider switching. Based on the capability report this will be near `AgentBrain.ts` or a separate `PrivacyRouter.ts`.

**What to copy:** The PII masking logic, the provider switching logic, and the routing decision function.

**What to strip:**
- Remove `ctx.tenantId` policy loading from Prisma — replace with an injected `PrivacyConfig` object:
  ```typescript
  interface PrivacyConfig {
    piiPatterns: RegExp[];
    primaryProvider: 'anthropic' | 'openai' | 'ollama';
    fallbackProvider?: 'anthropic' | 'openai' | 'ollama';
    routeLocalIfPii: boolean;
  }
  ```
- Remove mock/stub provider implementations — replace with a `LLMProvider` interface that callers implement

**What to add:**
- A `MaskedPayload` type that wraps the sanitised prompt alongside a `redactionMap` so the response can be unmasked after the LLM returns
- A `PrivacyRouterMetrics` type tracking: `{ piiDetections: number; localRoutings: number; fallbackActivations: number }`

**Output:** `/shared/ts/privacy-router/index.ts`

---

### A5 — AgentBrain (core loop only)

**Source file:** `apps/api/src/agents/AgentBrain.ts`

**What to copy:** The finite-state machine ReAct loop — the `while (iteration < maxIterations)` core, the tool call routing, and the `status: 'paused'` gate suspension logic.

**What to strip:**
- Remove all hardcoded provider SDK calls (Anthropic, OpenAI) — replace with a `LLMProvider` interface call
- Remove direct `PolicyEngine` instantiation — accept it as a constructor injection
- Remove direct `ToolRegistry` instantiation — accept it as a constructor injection
- Remove direct `SessionLane` usage — the brain should not know about serialisation; that's the caller's concern
- Remove all `AuditService` direct calls — replace with an event emitter: `brain.on('tool_execute_start', ...)`, `brain.on('tool_execute_end', ...)`, `brain.on('loop_complete', ...)`

**What to add:**
- Parallel tool execution: inside the tool call block, replace the sequential `for (const toolCall of assistantResponse.toolCalls)` with `Promise.allSettled()`. Feed all results back simultaneously. This is listed as a capability gap in the source — fix it during extraction.
- A `BrainConfig` interface: `{ maxIterations: number; pauseOnGate: boolean; provider: LLMProvider; policyEngine?: PolicyEngine; toolRegistry: ToolRegistry }`

**Output:** `/shared/ts/agent-brain/index.ts`

---

### A6 — ChannelRouter

**Source file:** `apps/api/src/agents/ChannelRouter.ts` (or equivalent — look for the file mapping Telegram/Discord/WebChat to `AgentContext`)

**What to copy:** The channel normalisation logic — the adapter pattern that converts disparate payloads to a unified context shape.

**What to strip:**
- Remove hardcoded channel names as string literals — replace with a `ChannelAdapter` interface that each channel implements
- Remove any direct HTTP response handling — the router should emit a normalised `AgentContext` only; response routing is the caller's concern

**What to add:**
- A `HeartbeatAdapter` — a channel type that represents asynchronous webhook/background events. It should produce an `AgentContext` with `isHeartbeat: true` so the brain can route to silent `HEARTBEAT_OK` processing without broadcasting.
- A `ChannelRegistry` that allows dynamic registration of new channel adapters at runtime

**Output:** `/shared/ts/channel-router/index.ts`

---

## EXTRACTION BLOCK B — Python primitives from `/codebase-b/`

---

### B1 — Temporal Workflow scaffold

**Source file:** `services/cephly-temporal/backend/app/workflows/campaign.py`

**What to copy:** The `CampaignWorkflow` class structure, the `@workflow.defn` / `@workflow.run` pattern, the signal handling pattern, and the human checkpoint activity pattern.

**What to strip:**
- Remove all PE-specific activity imports (`trigger_financial_audit`, `trigger_legal_audit`, `trigger_seller_call`, etc.)
- Remove `Deal` model references — replace with a generic `WorkflowEntity` TypedDict: `{ entity_id: str; tenant_id: str; state: dict; metadata: dict }`
- Remove hardcoded 60-day timeout values — make all timeouts configurable via `WorkflowConfig`
- Remove direct references to `MatchmakerAgent`

**What to add:**
- A `BaseWorkflow` abstract class with: `run(entity: WorkflowEntity) -> WorkflowResult`, `on_signal(signal: WorkflowSignal) -> None`, `on_human_approval(approval: HumanApprovalSignal) -> None`
- An `ActivityRegistry` — a dict that maps string activity names to callables, so workflows can be configured without hardcoded imports
- A `WorkflowConfig` dataclass: `{ tenant_id: str; max_duration_days: int; activities: list[str]; human_checkpoint_activities: list[str]; retry_policy: RetryPolicy }`

**Output:** `/shared/py/temporal-workflow/workflow.py` (BaseWorkflow + WorkflowConfig), `activities.py` (ActivityRegistry pattern), `types.py` (WorkflowEntity, WorkflowSignal, WorkflowResult, HumanApprovalSignal)

---

### B2 — Autonomy Threshold

**Source file:** `services/cephly-temporal/backend/app/services/autonomy_threshold.py`

**What to copy:** `get_autonomy_threshold()`, `_compute_from_history()`, the cold-start logic, the median computation, and the clamp bounds.

**What to strip:**
- Remove direct `AgentThought` ORM model import — replace with an injected `TelemetryStore` protocol:
  ```python
  class TelemetryStore(Protocol):
      async def get_approved_scores(self, tenant_id: str, limit: int) -> list[float]: ...
      async def record_decision(self, tenant_id: str, score: float, approved: bool) -> None: ...
  ```
- Remove hardcoded constants (25, 10, 40) — make them `ThresholdConfig` fields with those as defaults
- Remove SQLAlchemy session dependency from function signature

**What to add:**
- `ThresholdConfig` dataclass: `{ cold_start_value: float = 25.0; min_clamp: float = 10.0; max_clamp: float = 40.0; min_decisions_before_adapting: int = 10 }`
- `ThresholdService` class that wraps the functions and holds the injected `TelemetryStore` and `ThresholdConfig`
- A `ThresholdExplanation` return type alongside the threshold value: `{ threshold: float; source: 'cold_start' | 'computed'; decision_count: int; confidence: str }`

**Output:** `/shared/py/autonomy-threshold/threshold.py`, `types.py`

---

### B3 — Skill Registry

**Source files:** `services/callum-voice/agent/skills/skill_engine.py`, `services/callum-voice/agent/skills/base_skill.py`

**What to copy:** `SkillEngine`, `BaseSkill`, `get_tools()`, `get_prompt()`, `on_call_start()`, `on_call_end()`, the hot-reload filesystem watcher.

**What to strip:**
- Remove hardcoded `CEPHLY_URL` and all PE-specific callback endpoints from `PESellerQualificationSkill` — that skill stays in aBOS, not in `/shared/`
- Remove `SkillState` coupling to voice call lifecycle specifically — generalise to `SkillExecutionContext`: `{ session_id: str; tenant_id: str; metadata: dict }`
- Remove `OpenClaw` thought emission from skill handlers

**What to add:**
- A generic `WebhookConfig` dataclass replacing hardcoded Cephly callbacks: `{ url: str; headers: dict; retry_attempts: int = 3; timeout_seconds: int = 10 }`
- `BaseSkill` should accept an optional `webhook: WebhookConfig | None` — skills that need to signal a downstream system configure it at instantiation
- A `SkillResult` type: `{ outcome: str; signals: list[dict]; score: float | None; webhook_delivered: bool }`

**Output:** `/shared/py/skill-registry/engine.py`, `base.py`, `types.py`

---

### B4 — Audit Agents (base class only)

**Source files:** `services/cephly-temporal/backend/app/agents/financial_agent.py`, `services/cephly-temporal/backend/app/agents/legal_agent.py`

**What to copy:** The `BaseSpecialistAgent` class (if it exists), the `_run_reasoning_loop()` pattern, the cross-examination pattern (passing one agent's output to another as input), and the structured findings output shape.

**What to strip:**
- Remove PE-specific prompts — strip all `EBITDA`, `valuation multiples`, `NDA`, `legal audit` language
- Remove hardcoded Anthropic and OpenAI client instantiation — replace with an injected `LLMClient` protocol:
  ```python
  class LLMClient(Protocol):
      async def complete(self, messages: list[Message], system: str | None, max_tokens: int) -> LLMResponse: ...
  ```
- Remove hardcoded valuation heuristics from the fallback logic — replace with a configurable `FallbackStrategy` enum: `{ CONSERVATIVE | NEUTRAL | RAISE_ERROR }`
- Remove direct `MemoryService` import — accept it as optional injection

**What to add:**
- `AuditConfig` dataclass: `{ agent_name: str; system_prompt: str; max_iterations: int; risk_weight: float; fallback_strategy: FallbackStrategy }`
- `AuditFinding` dataclass: `{ agent_name: str; risk_score: float; confidence: float; summary: str; flags: list[str]; raw_reasoning: str }`
- `CrossExaminationResult` dataclass: `{ primary: AuditFinding; challenger: AuditFinding; consensus_risk: float; unresolved_conflicts: list[str] }`
- A `run_cross_examination(primary_agent, challenger_agent, context)` module-level function that orchestrates the adversarial flow generically

**Output:** `/shared/py/audit-agents/base_agent.py`, `types.py`

---

### B5 — Shared Models

**Source files:** `packages/shared-python-models/shared_python_models/models/deal.py`, `packages/shared-python-models/shared_python_models/models/workflow.py`

**What to copy:** `WorkflowSignal`, `HumanApprovalSignal`. The structural pattern of Pydantic BaseModel with Field validation and versioning.

**What to strip:**
- Remove `DealIntakePayload`, `DealAuditResult`, `DealResponse` — those stay in aBOS, they are domain models not shared primitives
- Remove `seller_motivation`, `valuation`, deal-specific enum values
- Remove domain-specific workflow signal names

**What to add:**
- `EntityIntakePayload` — generic replacement for `DealIntakePayload`: `{ entity_id: str; tenant_id: str; workflow_type: str; payload: dict; submitted_at: datetime }`
- `AuditResult` — generic replacement for `DealAuditResult`: `{ entity_id: str; agent_name: str; risk_score: float; findings: list[str]; approved: bool }`
- A `schema_version` field (string, e.g. `"1.0.0"`) on every model — this enables the workflow versioning strategy from the production plan

**Output:** `/shared/py/shared-models/models.py`

---

### B6 — Idempotency Middleware

**Source file:** `services/cephly-temporal/backend/app/middleware/idempotency.py`

**What to copy:** The entire middleware. This is already close to generic.

**What to strip:**
- Remove any PE-specific key formatting — the key format should be passed in, not constructed internally
- Remove direct Redis import assumption — accept a `CacheBackend` protocol

**What to add:**
- `IdempotencyConfig`: `{ ttl_seconds: int = 86400; key_header: str = 'Idempotency-Key'; store_response_body: bool = True }`
- A `CacheBackend` protocol so Redis, Memcached, or in-memory can be injected

**Output:** `/shared/py/idempotency/middleware.py`

---

## Validation checklist — run before declaring Phase 0 complete

Claude Code: after completing all extraction tasks above, verify the following before stopping:

- [ ] Every file in `/shared/` imports only from within `/shared/` or from standard library / declared third-party dependencies. Zero imports from `/codebase-a/` or `/codebase-b/`.
- [ ] Every extracted class has at least one dependency it previously hardcoded now injected via interface/protocol.
- [ ] `PolicyEngine` has zero Prisma imports.
- [ ] `AgentBrain` has zero hardcoded Anthropic or OpenAI SDK imports.
- [ ] `BaseSpecialistAgent` has zero PE-specific prompt strings.
- [ ] `ThresholdService` has zero SQLAlchemy imports.
- [ ] Every `README.md` exists and contains at minimum: one-sentence description, constructor/init signature, one usage example.
- [ ] `/shared/ts/` has a root `package.json` declaring it as `@platform/shared-ts` with named exports for each primitive.
- [ ] `/shared/py/` has a root `pyproject.toml` declaring it as `platform-shared` with each primitive as a submodule.

Do not proceed to Phase 1 until every checkbox above passes.

---

*Phase 0 of 4. Output: `/shared/` folder with 12 extracted, generalised, dependency-injected primitives ready for composition.*
*Next: `PHASE_1_CORE_INTEGRATION.md`*
