# PHASE 4 — Scale & Second Vertical

> **Prerequisite:** Phase 2 is stable in production with at least 3 active tenants. Phase 3 is published and has at least one external developer using it.
>
> **Claude Code instructions:** This phase has two parallel tracks. Track A addresses scaling bottlenecks that will appear under real multi-tenant load. Track B adds a second workflow vertical to prove the platform is genuinely domain-agnostic. Run Track A first — do not add a second vertical on infrastructure that hasn't been proven at scale.

---

## TRACK A — Infrastructure scaling

---

### A1 — Distributed transaction guarantees

**The gap:** Cross-service calls (Callum → Cephly, Cephly → DocuSign) are currently fire-and-forget with Temporal retry. A network partition can produce state divergence.

**Using from `/shared/`:** `IdempotencyMiddleware`, `BaseWorkflow`

**What to build in `/platform/workflows/shared-workflow-base/`:**

A `SagaWorkflow` mixin that adds compensation activity support to `TenantWorkflow`:

```python
class SagaWorkflow(TenantWorkflow):
    compensation_stack: list[ActivityCompensation] = []

    async def execute_with_compensation(
        self,
        activity: Callable,
        compensation: Callable,
        *args
    ) -> Any:
        result = await workflow.execute_activity(activity, *args)
        self.compensation_stack.append(ActivityCompensation(fn=compensation, args=args))
        return result

    async def rollback(self) -> None:
        for comp in reversed(self.compensation_stack):
            await workflow.execute_activity(comp.fn, *comp.args)
```

**Register compensation activities for each side-effecting activity in the PE vertical:**

| Activity | Compensation |
|---|---|
| `generate_and_send_nda` | `void_docusign_envelope` |
| `trigger_seller_call` | `terminate_livekit_room` |
| `trigger_financial_audit` | `archive_audit_result` (soft delete) |

**Add idempotency keys to all cross-service HTTP calls:**
- Every Temporal activity that makes an outbound HTTP call must include an `Idempotency-Key` header: `{workflow_id}::{activity_name}::{attempt_number}`
- Use `activity.info().attempt` for the attempt number
- The `IdempotencyMiddleware` from `/shared/py/idempotency/` handles the receiving end

---

### A2 — Semantic tool retrieval (fixes architecture.md capability gap)

**The gap:** `ToolRegistry.getSchemas()` passes all tools to the LLM. Above ~50 tools this bloats the prompt and degrades reasoning quality.

**What to build in `/shared/ts/tool-registry/`** (this is a `/shared/` update — use a minor version bump):

Add a `SemanticToolRetriever` that:
1. On tool registration, generates a short embedding of the tool's description using a cheap embedding model (text-embedding-3-small or equivalent)
2. Stores embeddings in a Redis vector index (use `redis-stack` with the vector similarity module, or fall back to a simple cosine similarity implementation if redis-stack is not available)
3. Exposes `getRelevantSchemas(userMessage: string, topK: number = 10): Tool[]` — returns the `topK` most semantically relevant tools for the current user message
4. `AgentBrain` calls `getRelevantSchemas(currentMessage)` instead of `getSchemas()` on each iteration

**Fallback:** if the vector index is unavailable, fall back to `getSchemas()` with a logged warning. Never hard-fail on a performance optimisation.

**Test:** Register 60 tools. Verify that a message about "sending an email" returns email-related tools in the top 5, not random tools from the registry.

---

### A3 — Workflow versioning (production safety)

**The gap:** Deploying new workflow logic breaks in-flight workflows. This must be solved before the tenant count grows beyond a handful.

**Using from `/shared/`:** `BaseWorkflow`, `WorkflowConfig`

**What to add to `/platform/workflows/shared-workflow-base/`:**

1. A `workflow_version` field on `TenantWorkflowConfig` — defaults to `"1.0.0"`
2. Every activity name in `ActivityRegistry` is prefixed with the workflow version: `pe_acquisition_v1_trigger_seller_call`
3. A `WorkflowVersionRouter` that, on new workflow start, always routes to the latest version. In-flight workflows remain on the version they started with.
4. A `drain_old_version(workflow_type: str, version: str)` admin utility that returns the count of in-flight workflows still running on a specific version — ops use this to know when it's safe to decommission old activity workers.

**Deployment procedure to document in `/platform/monitoring/RUNBOOKS.md`:**

```
1. Deploy new activity workers alongside old ones (both versions in the task queue)
2. Update WorkflowVersionRouter to route new starts to new version
3. Run: GET /admin/workflows/pe_acquisition/versions to see in-flight count per version
4. When old version count reaches 0: decommission old activity workers
5. Total downtime: zero
```

---

### A4 — AgentThought partitioning and retention

**The gap:** Unbounded thought storage will cause operational pain within weeks of multi-tenant load.

**What to build in `/platform/` (Python migrations):**

1. Add a Temporal background workflow `ThoughtRetentionWorkflow` that runs daily:
   - For each tenant: archive thoughts older than `tenant.retention_days` to S3 as Parquet
   - Delete from PostgreSQL after S3 archive confirmed
   - Log `{ tenant_id, thoughts_archived, thoughts_deleted, s3_path, duration_ms }` to a `retention_audit` table

2. Add PostgreSQL partition creation to a weekly Temporal workflow `PartitionMaintenanceWorkflow`:
   - Creates next month's partition on the first of each month
   - Alerts if a partition for the current month does not exist

3. Add a `GIN` index on `agent_thoughts.message` (JSONB) and a B-tree index on `(tenant_id, agent_name, created_at)`.

**Migration:** Write as an Alembic migration. Test on staging with a data clone before running on production.

---

## TRACK B — Second vertical: Insurance Claims Processing

> **Why insurance claims:** The workflow maps almost 1:1 to PE acquisition. It has multi-week duration, external dependencies (adjuster coordination, fraud detection), human approval gates, and high compliance requirements. It proves the platform is domain-agnostic without requiring new infrastructure.

---

### B1 — Claims workflow activities

**Create `/platform/workflows/insurance-claims/activities.py`** with:

| Activity | Maps to PE equivalent |
|---|---|
| `receive_claim_intake` | `seed_deal` (Vate Scraper equivalent) |
| `assign_adjuster` | `trigger_seller_call` (qualification) |
| `request_supporting_documents` | `generate_and_send_nda` |
| `run_fraud_detection_audit` | `trigger_financial_audit` |
| `run_coverage_compliance_audit` | `trigger_legal_audit` |
| `human_claims_review` | `human_approval_checkpoint` |
| `process_settlement` | `process_fund_transfer` |
| `notify_policyholder` | `retail_matchmaking` (outcome communication) |

Register these in `INSURANCE_CLAIMS_ACTIVITIES = ActivityRegistry(...)`.

---

### B2 — Claims specialist agents

**Create `/platform/workflows/insurance-claims/agents.py`** with:

Two `BaseSpecialistAgent` subclasses with claims-specific `AuditConfig`:

- `FraudDetectionAgent` — system prompt focused on claim inconsistency patterns, inflated valuations, timeline discrepancies. Risk flags: `SUSPICIOUS_TIMING`, `INFLATED_ESTIMATE`, `PRIOR_CLAIM_PATTERN`.
- `CoverageComplianceAgent` — system prompt focused on policy terms, exclusion clauses, jurisdictional requirements. Risk flags: `EXCLUSION_APPLIES`, `COVERAGE_LIMIT_EXCEEDED`, `DOCUMENTATION_INCOMPLETE`.

Cross-examination: `FraudDetectionAgent` findings are passed to `CoverageComplianceAgent` for challenge. A high fraud risk score should prompt the coverage agent to scrutinise exclusion clauses more carefully.

---

### B3 — Claims workflow registration

**In `/platform/tenants/`:** Add `insurance_claims` as a provisionable `workflow_type`.

**In `TenantWorkflowConfig`:** Register the new activities and agents. A tenant with `workflow_types: ['pe_acquisition', 'insurance_claims']` can run both workflows independently with their own threshold configurations.

**Test:** Provision a test tenant with `workflow_type: 'insurance_claims'`. Run a synthetic claim end-to-end using the canary runner. Verify `CrossExaminationResult` from fraud + coverage agents produces a `consensus_risk` score and a list of `unresolved_conflicts`.

---

## Phase 4 completion checklist

**Track A:**
- [ ] Saga compensation fires correctly when an activity fails after 3 retries — verify `void_docusign_envelope` is called if NDA generation succeeds but a later activity fails
- [ ] Semantic tool retrieval tested with 60+ registered tools — top-10 relevance verified by a human reviewer
- [ ] Workflow versioning in place — a deployment of new workflow code does not affect any in-flight workflow
- [ ] `ThoughtRetentionWorkflow` has run at least once and S3 archive is confirmed
- [ ] `PartitionMaintenanceWorkflow` has created next month's partition correctly

**Track B:**
- [ ] Insurance claims workflow runs end-to-end in canary tenant
- [ ] `FraudDetectionAgent` and `CoverageComplianceAgent` produce a `CrossExaminationResult` with at least one `unresolved_conflict` on a deliberately ambiguous test claim
- [ ] A tenant can be provisioned with both `pe_acquisition` and `insurance_claims` workflow types and run them independently without data bleed between workflows

---

## What comes after Phase 4

At this point the platform is:
- Multi-tenant, isolated, and retention-managed
- Running two proven workflow verticals
- Backed by an open framework with external users
- Instrumented for production with synthetic monitoring

The next wave of work is commercial, not technical:

- **Third vertical** (clinical trials or legal contract lifecycle — both mapped in the original capability reports)
- **Skill marketplace** — allowing tenants to publish and subscribe to `SkillEngine` skills
- **Self-serve onboarding** — removing the manual engineer-per-tenant provisioning step
- **Horizontal SaaS pricing model** — per-workflow-execution billing tied to the `WorkflowResult` audit trail

None of those require architectural changes. They require the platform to be proven, documented, and trusted. Phases 0–4 get you there.

---

*Phase 4 of 4. Output: a scaled, multi-vertical, production-hardened platform with a live open-source framework layer.*
