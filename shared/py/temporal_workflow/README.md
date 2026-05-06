# Temporal Workflow Scaffold

Abstract base classes and patterns for building Temporal workflows with configurable activities, signal handling, and human approval checkpoints.

## BaseWorkflow

```python
from temporalio import workflow
from shared.py.temporal_workflow.workflow import BaseWorkflow
from shared.py.temporal_workflow.types import WorkflowEntity, WorkflowResult, WorkflowConfig, WorkflowStatus

@workflow.defn
class MyAcquisitionWorkflow(BaseWorkflow):
    @workflow.run
    async def run(self, entity: WorkflowEntity) -> WorkflowResult:
        self.configure(WorkflowConfig(tenant_id=entity["tenant_id"]))

        # Execute activities by string name
        result = await workflow.execute_activity(
            "run_financial_audit",
            args=[entity["entity_id"]],
            start_to_close_timeout=timedelta(minutes=5),
            retry_policy=self.build_retry_policy(),
        )

        # Wait for human approval (blocks durably)
        approval = await self.wait_for_approval(timeout_days=30)
        if not approval["approved"]:
            return WorkflowResult(status=WorkflowStatus.FAILED, entity_id=entity["entity_id"])

        return WorkflowResult(status=WorkflowStatus.COMPLETED, entity_id=entity["entity_id"], output=result)
```

## ActivityRegistry

```python
from shared.py.temporal_workflow.activities import ActivityRegistry

registry = ActivityRegistry()
registry.register("run_financial_audit", my_audit_function)
registry.register("send_notification", my_notify_function)

fn = registry.get("run_financial_audit")
```
