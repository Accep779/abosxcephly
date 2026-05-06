# Shared Models

Generic Pydantic models for cross-service communication — every model includes a `schema_version` field for forward-compatible workflow versioning.

## Models

| Model | Replaces | Purpose |
|-------|----------|---------|
| `EntityIntakePayload` | `DealIntakePayload` | Submit an entity into a workflow |
| `AuditResult` | `DealAuditResult` | Structured audit agent output |
| `WorkflowSignal` | Domain-specific signals | Generic Temporal workflow signal |
| `HumanApprovalSignal` | Domain-specific approval | Human checkpoint signal |

## Usage

```python
from shared.py.shared_models.models import EntityIntakePayload, AuditResult

intake = EntityIntakePayload(
    entity_id="abc-123",
    tenant_id="acme-corp",
    workflow_type="acquisition",
    payload={"name": "Target Corp", "value": 2500000},
)

result = AuditResult(
    entity_id="abc-123",
    agent_name="FinancialAuditor",
    risk_score=35.0,
    findings=["Healthy margins"],
    approved=True,
)
```
