# PHASE 1 — Core Integration

> **Prerequisite:** Phase 0 complete. `/shared/` folder exists and all 12 primitives pass the Phase 0 validation checklist.
>
> **Claude Code instructions:** This phase wires the shared primitives into both existing codebases. You are not building new features — you are replacing existing implementations with the extracted shared versions. Work one integration seam at a time in the order listed. Run tests after each seam before moving to the next.
>
> **Do not modify files in `/shared/` during this phase.** If you find a gap in a shared primitive, note it and continue — fix it in a separate commit after this phase is complete.

---

## Integration map overview

```
/codebase-a/ (TypeScript)
  AgentBrain          ← replace internal policy + tool instantiation with /shared/ts/ versions
  SessionLane         ← replace with /shared/ts/session-lane/ (already extracted, just redirect imports)
  PrivacyRouter       ← replace with /shared/ts/privacy-router/
  ChannelRouter       ← replace with /shared/ts/channel-router/

/codebase-b/ (Python / aBOS)
  acquisition_activities.py   ← replace hardcoded LLM clients with shared LLMClient protocol
  financial_agent.py          ← replace with BaseSpecialistAgent from /shared/py/audit-agents/
  legal_agent.py              ← replace with BaseSpecialistAgent from /shared/py/audit-agents/
  autonomy_threshold.py       ← replace with ThresholdService from /shared/py/autonomy-threshold/
  processMessage (entry)      ← wrap with SessionLaneQueue from /shared/ts/session-lane/
```

---

## SEAM 1 — Replace aBOS LLM clients with shared LLMClient protocol

**Files to modify in `/codebase-b/`:**
- `services/cephly-temporal/backend/app/agents/financial_agent.py`
- `services/cephly-temporal/backend/app/agents/legal_agent.py`
- `services/cephly-temporal/backend/app/activities/acquisition_activities.py`

**What to do:**

1. Import `LLMClient` protocol from `/shared/py/audit-agents/types.py`
2. Create two concrete adapter classes in `/codebase-b/services/cephly-temporal/backend/app/llm/`:
   - `AnthropicAdapter(LLMClient)` — wraps the existing `client.messages.create` call
   - `OpenAIAdapter(LLMClient)` — wraps the existing `client.chat.completions.create` call
3. In `financial_agent.py` and `legal_agent.py`: replace direct SDK instantiation with constructor injection. The agents now accept `llm_client: LLMClient` in `__init__`.
4. In `acquisition_activities.py`: instantiate the appropriate adapter based on environment config (`LLM_PROVIDER=anthropic|openai`) and inject into the agents.

**Also add PrivacyRouter as a wrapper around the adapters:**
- Import `PrivacyRouter` from `/shared/ts/privacy-router/` — this is a TypeScript module, so you need a thin Python HTTP wrapper or use the existing OpenClaw Gateway as the routing point. Given the polyglot nature of this stack, the cleanest approach is: route all LLM calls from Python through OpenClaw Gateway (which runs Node.js) so PrivacyRouter runs in its native TypeScript environment. Add an `OpenClawLLMAdapter(LLMClient)` that POSTs to `OPENCLAW_URL/api/v1/llm/complete` rather than calling Anthropic directly.
- This means PII masking and provider fallback happen at the Gateway layer, not per-service.

**Test:** Run the existing financial audit and legal audit activity tests. Both should pass with the new adapters. Verify that swapping `LLM_PROVIDER=openai` to `LLM_PROVIDER=anthropic` in env requires zero code changes.

---

## SEAM 2 — Replace aBOS specialist agents with shared BaseSpecialistAgent

**Files to modify in `/codebase-b/`:**
- `services/cephly-temporal/backend/app/agents/financial_agent.py`
- `services/cephly-temporal/backend/app/agents/legal_agent.py`

**What to do:**

1. Import `BaseSpecialistAgent`, `AuditConfig`, `AuditFinding` from `/shared/py/audit-agents/base_agent.py`
2. Refactor `FinancialSpecialistAgent` to extend `BaseSpecialistAgent`:
   - Move PE-specific prompts to a `prompts/financial_audit.py` file in `/codebase-b/` — they belong in the domain codebase, not the shared layer
   - Pass the prompt at instantiation via `AuditConfig(agent_name='financial', system_prompt=FINANCIAL_SYSTEM_PROMPT, ...)`
   - The reasoning loop, cross-examination wiring, and `AuditFinding` output shape now come from the shared base
3. Do the same for `LegalSpecialistAgent`
4. In `acquisition_activities.py`: replace the existing cross-examination logic with `run_cross_examination(financial_agent, legal_agent, context)` from `/shared/py/audit-agents/base_agent.py`

**Test:** Run a full audit activity in staging. Verify `CrossExaminationResult` contains both `primary` and `challenger` findings and that `consensus_risk` is computed correctly.

---

## SEAM 3 — Replace aBOS autonomy threshold with shared ThresholdService

**Files to modify in `/codebase-b/`:**
- `services/cephly-temporal/backend/app/services/autonomy_threshold.py`
- `services/cephly-temporal/backend/app/activities/acquisition_activities.py`
- `services/cephly-temporal/backend/app/routers/deals.py`

**What to do:**

1. Import `ThresholdService`, `ThresholdConfig`, `TelemetryStore` from `/shared/py/autonomy-threshold/threshold.py`
2. Implement `AgentThoughtTelemetryStore(TelemetryStore)` in `/codebase-b/` — this is the concrete adapter that reads from the `AgentThought` SQLAlchemy table. Keep the SQLAlchemy dependency here, in the domain codebase, not in `/shared/`.
3. Instantiate `ThresholdService(store=AgentThoughtTelemetryStore(session), config=ThresholdConfig())` in the FastAPI dependency injection layer
4. In `acquisition_activities.py`: replace the direct `get_autonomy_threshold()` call with `threshold_service.get_threshold(tenant_id)` — now tenant-scoped (this also prepares for Phase 2 multi-tenancy)
5. The `ThresholdExplanation` return type now surfaces in the approval gateway response — update `deals.py` to include it in the human review payload so operators can see why a deal was escalated

**Test:** Verify cold-start behaviour (new tenant returns 25.0 with `source: 'cold_start'`). Verify adaptation triggers after 10 decisions. Verify the clamp bounds hold.

---

## SEAM 4 — Wrap codebase-a AgentBrain with shared primitives

**Files to modify in `/codebase-a/`:**
- `apps/api/src/agents/AgentBrain.ts`

**What to do:**

The existing `AgentBrain.ts` has already been extracted to `/shared/ts/agent-brain/`. Now replace the original with a thin domain wrapper that instantiates the shared brain with the codebase-a specific configuration:

1. Create `apps/api/src/agents/CephlyAgentBrain.ts` — this is the domain-specific brain that:
   - Imports `AgentBrain` from `/shared/ts/agent-brain/`
   - Imports `PolicyEngine` from `/shared/ts/policy-engine/`
   - Imports `ToolRegistry` from `/shared/ts/tool-registry/`
   - Instantiates a `PrismaBackedPolicyLoader` (defined in `/codebase-a/` — keeps Prisma in the domain layer)
   - Wires the `AuditService` as an event listener on `brain.on('tool_execute_end', ...)` instead of being called internally
2. Delete or stub out the original `AgentBrain.ts` internals — the shared version is now canonical
3. Verify the `pauseOnGate: true` config is set — this preserves the `status: 'paused'` + `gateId` behaviour from the original

**Test:** Run the existing ReAct loop integration tests. Verify that tool calls are now parallelised (the `Promise.allSettled` fix from Phase 0 is active). Measure latency improvement on multi-tool responses.

---

## SEAM 5 — Add SessionLaneQueue to aBOS processMessage

**Context:** aBOS does not currently have session serialisation. This seam adds it.

**The challenge:** aBOS is Python; `SessionLaneQueue` is TypeScript. The integration point is OpenClaw Gateway, which is already the Node.js entry layer that receives incoming requests before they hit aBOS.

**What to do:**

1. In OpenClaw Gateway (`/codebase-a/apps/api/` — or wherever the Gateway lives): import `SessionLaneQueue` from `/shared/ts/session-lane/`
2. Any incoming request to `/api/deals/*` that triggers a workflow action should be wrapped in the lane queue: `lane.enqueue(`deal:${dealId}`, payload, () => forwardToaBOS(payload))`
3. This means concurrent dashboard edits to the same deal are serialised at the Gateway before they reach Temporal — fixing the listed aBOS capability gap ("cannot handle concurrent modifications to deal data during active workflow execution")
4. The `laneId` format for aBOS is `deal:{dealId}` — make this configurable in the Gateway's environment config

**Test:** Simulate two concurrent POST requests to the same `dealId`. Verify only one proceeds at a time and the second waits in the queue rather than being rejected or causing a race condition.

---

## SEAM 6 — Connect ChannelRouter heartbeats to aBOS workflow monitoring

**What to do:**

1. In `/codebase-a/`: configure a `HeartbeatAdapter` in `ChannelRouter` that fires on Temporal workflow status change webhooks
2. When a workflow activity completes or a deal advances state, Temporal emits a webhook — route this through `ChannelRouter` as a heartbeat event
3. The `AgentBrain` processes the heartbeat with `isHeartbeat: true` — if no action is needed (deal is progressing normally), it returns `HEARTBEAT_OK` silently
4. Only if the brain determines intervention is needed (e.g. a deal has been stuck at human approval for 48 hours past the expected window) does it emit a notification to the relevant channel

**Configuration to add** in `/codebase-b/`:
- A Temporal workflow signal that fires a webhook on state change — add to `campaign.py`
- The webhook URL points to the OpenClaw Gateway heartbeat endpoint

**Test:** Run a test deal to completion. Verify no heartbeat notifications are sent for normal progression. Manually stall a deal at human approval and verify an escalation notification fires after the configured timeout.

---

## Phase 1 completion checklist

- [ ] All 6 seams implemented and tested
- [ ] Zero direct Anthropic/OpenAI SDK calls remain in `/codebase-b/` agent files — all routed through adapters
- [ ] `ThresholdService` is tenant-scoped (accepts `tenant_id` parameter)
- [ ] `AgentBrain` tool calls are parallelised
- [ ] Concurrent deal requests are serialised at the Gateway
- [ ] Heartbeat monitoring is live on at least one channel
- [ ] All existing tests in both codebases pass
- [ ] No imports from `/codebase-a/` in `/codebase-b/` or vice versa — cross-system communication only through the Gateway or `/shared/`

---

*Phase 1 of 4. Output: both codebases now share primitives from `/shared/`, race conditions are eliminated, LLM clients are abstracted, and agents are serialised and monitored.*
*Next: `PHASE_2_REGULATED_PLATFORM.md`*
