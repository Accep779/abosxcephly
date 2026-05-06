# PHASE 2 — Regulated Industry Platform

> **Prerequisite:** Phase 1 complete. All 6 seams pass. Both codebases consume from `/shared/`.
>
> **Claude Code instructions:** This phase builds the first shippable product on top of the integrated stack. You are building net-new features in a new `/platform/` directory, composing from `/shared/`. Do not modify `/codebase-a/` or `/codebase-b/` during this phase except to add the multi-tenancy columns specified in Seam 2 of Phase 1 (if not already done).
>
> **What this builds:** A regulated industry autonomous process platform. The PE acquisition use case is the first vertical. The architecture must be domain-agnostic so a second vertical (insurance claims, clinical trials, legal contract lifecycle) can be added by registering new workflow activities and audit prompts — not by changing the platform code.

---

## New directory to create

```
/platform/
  /api/                     — new unified API gateway (replaces OpenClaw for external consumers)
  /workflows/
    /pe-acquisition/        — PE vertical: activities, prompts, skill configs
    /shared-workflow-base/  — domain-agnostic workflow scaffold using /shared/py/temporal-workflow/
  /tenants/                 — tenant provisioning, config, and onboarding
  /dashboard/               — Command Center UI (extend existing or rebuild as needed)
  /monitoring/              — synthetic canary, alerting config, runbook triggers
```

---

## BUILD 1 — Multi-tenant workflow engine

**Using from `/shared/`:** `BaseWorkflow`, `WorkflowConfig`, `ActivityRegistry`, `ThresholdService`, `AuditFinding`, `CrossExaminationResult`, `IdempotencyMiddleware`

**Using from `/codebase-b/`:** existing Temporal worker setup, PostgreSQL connection, `AgentThoughtTelemetryStore`

**What to build in `/platform/workflows/shared-workflow-base/`:**

A `TenantWorkflow` class that extends `BaseWorkflow` and adds:

```python
@dataclass
class TenantWorkflowConfig(WorkflowConfig):
    tenant_id: str
    workflow_type: str                    # e.g. 'pe_acquisition', 'insurance_claim'
    activity_registry: ActivityRegistry
    threshold_config: ThresholdConfig
    audit_configs: list[AuditConfig]      # one per specialist agent
    human_checkpoint_activities: list[str]
    notification_webhook: str | None
```

The `TenantWorkflow.run()` method should:
1. Load tenant config from the `tenants` table
2. Instantiate the correct activities from `ActivityRegistry` based on `workflow_type`
3. Run activities in sequence, pausing at `human_checkpoint_activities` for signal
4. After each audit-type activity, run `run_cross_examination()` if more than one audit agent is configured
5. Query `ThresholdService` before any autonomous approval decision
6. On completion, emit a structured `WorkflowResult` with full audit trail

**Register the PE acquisition workflow as the first `workflow_type`:**
- Move all activities from `/codebase-b/services/cephly-temporal/backend/app/activities/acquisition_activities.py` into `/platform/workflows/pe-acquisition/activities.py`
- Register them in an `ActivityRegistry` instance named `PE_ACQUISITION_ACTIVITIES`
- The `TenantWorkflow` with `workflow_type='pe_acquisition'` uses this registry

---

## BUILD 2 — Tenant provisioning system

**Using from `/shared/`:** `EntityIntakePayload`, `ThresholdConfig`, `SkillEngine`, `WebhookConfig`

**What to build in `/platform/tenants/`:**

A `TenantProvisioner` service with these operations:

```python
async def create_tenant(config: TenantCreateRequest) -> TenantRecord
async def get_tenant(tenant_id: str) -> TenantRecord
async def update_tenant_config(tenant_id: str, config: TenantConfigUpdate) -> TenantRecord
async def provision_workflow_type(tenant_id: str, workflow_type: str) -> WorkflowTypeConfig
async def rotate_api_key(tenant_id: str) -> str
async def deprovision_tenant(tenant_id: str) -> None
```

`TenantRecord` should contain:
- `tenant_id`, `name`, `created_at`, `status` (`active | suspended | deprovisioning`)
- `api_key_hash` (never store plaintext)
- `workflow_types: list[str]` — which workflow types this tenant has access to
- `threshold_config: ThresholdConfig` — tenant-specific autonomy threshold settings
- `llm_provider: str` — which LLM provider this tenant uses
- `retention_days: int` — thought storage retention policy
- `notification_channels: list[WebhookConfig]` — where to send escalations

**Admin-only API endpoints** (require `X-Admin-Key` header, separate from tenant API keys):
```
POST   /admin/tenants
GET    /admin/tenants/{tenant_id}
PATCH  /admin/tenants/{tenant_id}/config
POST   /admin/tenants/{tenant_id}/workflow-types
POST   /admin/tenants/{tenant_id}/rotate-key
DELETE /admin/tenants/{tenant_id}
```

**Onboarding checklist endpoint:**
```
GET /admin/tenants/{tenant_id}/onboarding-status
```
Returns a structured checklist: `{ docusign_configured: bool, livekit_configured: bool, llm_provider_tested: bool, first_canary_passed: bool, ... }`

---

## BUILD 3 — Sovereign policy layer (PolicyEngine → platform policy store)

**Using from `/shared/`:** `PolicyEngine`, `PolicyLoader`, `PolicyRecord`, `GateConfig`, `RiskLevel`

**What to build in `/platform/api/`:**

A `PlatformPolicyLoader(PolicyLoader)` concrete implementation that:
- Loads policies from the `tenant_policy` table (via Prisma in the Node.js layer)
- Caches policies in Redis per tenant with a 60-second TTL
- Invalidates cache via the existing pub/sub pattern when an admin updates a policy
- Supports parameter-level gating — this is the missing capability from architecture.md: a policy rule can now specify `{ tool: 'send_email', block_if: { field: 'domain', matches: ['competitor.com'] } }`

**Policy admin API:**
```
GET    /admin/tenants/{tenant_id}/policies
POST   /admin/tenants/{tenant_id}/policies
PUT    /admin/tenants/{tenant_id}/policies/{policy_id}
DELETE /admin/tenants/{tenant_id}/policies/{policy_id}
GET    /admin/tenants/{tenant_id}/policies/{policy_id}/audit-log
```

**Wire PolicyEngine into the unified `/platform/api/` gateway** so all tool execution requests from both the TS and Python sides pass through the same policy evaluation layer before executing.

---

## BUILD 4 — Omnichannel notification hub

**Using from `/shared/`:** `ChannelRouter`, `ChannelAdapter`, `HeartbeatAdapter`, `ChannelRegistry`

**What to build in `/platform/api/src/notifications/`:**

A `NotificationHub` that:
1. Receives workflow state change events from Temporal webhooks
2. Routes each event through the `HeartbeatAdapter` — the brain decides if it's worth notifying
3. If notification is warranted, looks up the tenant's `notification_channels` from `TenantRecord`
4. Dispatches to configured channels via `ChannelRegistry`

**Default channel adapters to implement:**
- `EmailAdapter` — sends via configured SMTP (already partially in aBOS)
- `WebhookAdapter` — generic HTTP POST to any `WebhookConfig` URL
- `DashboardAdapter` — pushes to the Command Center UI via existing SSE connection

**Channels to leave for future phases:** Slack, Telegram, Discord, SMS. The `ChannelRegistry` pattern means adding them later is just registering a new adapter — no core changes.

---

## BUILD 5 — Async context compaction (fixes architecture.md limitation)

**Using from `/shared/`:** `BaseWorkflow`, Temporal worker infrastructure

**What to build:**

Move `AgentBrain`'s synchronous `.compactHistory()` out of the hot path entirely.

In `/platform/workflows/shared-workflow-base/compaction_worker.py`:

```python
@activity.defn
async def compact_session_history(session_id: str, tenant_id: str) -> CompactionResult:
    # Loads full history from SessionService
    # Runs LLM summarisation
    # Writes compacted history back
    # Returns CompactionResult with token savings
```

Register this as a background Temporal activity that fires when `history_length > COMPACTION_THRESHOLD` (configurable per tenant, default 15 to match existing behaviour).

In `AgentBrain`: replace the synchronous `compactHistory()` call with a check — if history length exceeds threshold, enqueue the compaction activity and continue with uncompacted history for this turn. The compacted version is ready for the next turn. The user never blocks on an LLM call they didn't ask for.

**Test:** Send 20 messages to a session. Verify message 16 does not have elevated latency. Verify compaction runs asynchronously and the compacted history is visible from message 17 onward.

---

## BUILD 6 — Synthetic monitoring canary

**What to build in `/platform/monitoring/`:**

A `CanaryRunner` that:
1. Runs on a cron schedule (every 60 minutes)
2. Uses a dedicated `canary` tenant that is never exposed to real users
3. Creates a test entity, runs it through the full `TenantWorkflow`, automatically approves human checkpoints after 10 seconds
4. Records: total duration, per-activity duration, any fallback activations (DocuSign → email, voice → auto-qualify), LLM provider used
5. On failure or duration > 2x baseline: fires an alert to the configured ops webhook

**Expose canary status:**
```
GET /admin/monitoring/canary/latest
GET /admin/monitoring/canary/history?limit=24
```

---

## Phase 2 completion checklist

- [ ] `TenantWorkflow` successfully runs the PE acquisition flow end-to-end for at least 3 different tenant configurations
- [ ] `TenantProvisioner` creates tenants with isolated data (verified by trying to access tenant A's data with tenant B's API key — must return 403)
- [ ] `PolicyEngine` with parameter-level gating blocks `send_email` when domain matches blocklist
- [ ] Context compaction is async — verified by p99 latency on message 16 being ≤ p99 on message 1
- [ ] Synthetic canary runs hourly and has passed 72 consecutive hours without failure
- [ ] At least one real deal has been run end-to-end in the `canary` tenant
- [ ] Onboarding checklist endpoint returns accurate status for a freshly provisioned tenant

---

*Phase 2 of 4. Output: a shippable regulated industry platform. First vertical: PE acquisition. Architecture supports adding new verticals by registering activities and prompts only.*
*Next: `PHASE_3_OPEN_FRAMEWORK.md`*
