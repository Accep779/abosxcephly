"""
durable-workflow — minimal BaseWorkflow subclass with three activities
and one human checkpoint, running against a local Temporal dev server.

Run: python durable_workflow.py
Requires: temporal service running locally (docker run -p 7233:7233 temporalio/auto-setup:1.22.0)
"""

import asyncio
import sys
from pathlib import Path

# Add monorepo shared/py to path for local development
_MONOREPO_SHARED_PY = Path(__file__).resolve().parents[4] / "shared" / "py"
if _MONOREPO_SHARED_PY.exists():
    sys.path.insert(0, str(_MONOREPO_SHARED_PY.parent))

from temporal_workflow.workflow import BaseWorkflow
from temporal_workflow.types import (
    WorkflowConfig,
    WorkflowEntity,
    WorkflowResult,
    WorkflowStatus,
    RetryPolicy,
)


# ── Activities (these would be registered with the Temporal worker) ─────────────


async def activity_assess(entity_id: str) -> dict:
    """Activity 1: Initial risk assessment."""
    print(f"  📋 [activity_assess] Running assessment for {entity_id}")
    await asyncio.sleep(0.5)
    return {"risk_score": 35.0, "flagged": False}


async def activity_review(risk_score: float) -> dict:
    """Activity 2: Detailed review based on risk score."""
    print(f"  🔍 [activity_review] Reviewing score {risk_score}")
    await asyncio.sleep(0.5)
    return {"review_complete": True, "notes": "Standard review"}


async def activity_finalize(entity_id: str, review_output: dict) -> dict:
    """Activity 3: Finalise and close the entity."""
    print(f"  ✅ [activity_finalize] Finalising {entity_id}")
    await asyncio.sleep(0.3)
    return {"finalized": True, "entity_id": entity_id}


# ── Workflow definition ──────────────────────────────────────────────────────


class DemoWorkflow(BaseWorkflow):
    """
    Minimal workflow demonstrating three activities and one human checkpoint.

    In production, this would run on a real Temporal cluster with a worker
    that has the activities registered.
    """

    async def run(self, entity: WorkflowEntity) -> WorkflowResult:
        self.configure(
            WorkflowConfig(
                tenant_id=entity["tenant_id"],
                max_duration_days=30,
                activities=["activity_assess", "activity_review", "activity_finalize"],
                human_checkpoint_activities=["activity_review"],
                retry_policy=RetryPolicy(),
            )
        )

        entity_id = entity["entity_id"]
        print(f"\n🚀 Workflow starting for entity: {entity_id}")

        # Activity 1: Assessment
        assess_result = await self._execute_activity("activity_assess", entity_id)
        risk_score = assess_result.get("risk_score", 0)

        print(f"  📊 Assessment complete. Risk score: {risk_score}")

        # Human checkpoint: wait for approval if risk is elevated
        if risk_score > 30:
            print(f"  ⏸️  Human checkpoint: waiting for approval on elevated risk...")
            approval = await self.wait_for_approval(timeout_days=1)

            if not approval["approved"]:
                print(f"  ❌ Human rejected: {approval.get('notes', 'No notes')}")
                return WorkflowResult(
                    status=WorkflowStatus.FAILED,
                    entity_id=entity_id,
                    error=f"Human rejected: {approval.get('notes', 'No notes')}",
                )
            print(f"  ✅ Human approved by {approval.get('reviewer', 'unknown')}")

        # Activity 2: Review
        review_result = await self._execute_activity("activity_review", risk_score)
        print(f"  🔍 Review complete: {review_result}")

        # Activity 3: Finalise
        finalize_result = await self._execute_activity(
            "activity_finalize", entity_id, review_result
        )

        print(f"  ✅ Workflow complete for {entity_id}")
        return WorkflowResult(
            status=WorkflowStatus.COMPLETED,
            entity_id=entity_id,
            output=finalize_result,
        )

    async def _execute_activity(self, name: str, *args) -> dict:
        """Execute a registered activity by name."""
        activities = {
            "activity_assess": activity_assess,
            "activity_review": activity_review,
            "activity_finalize": activity_finalize,
        }
        if name not in activities:
            raise ValueError(f"Unknown activity: {name}")
        return await activities[name](*args)


async def run_workflow():
    print("=" * 60)
    print("durable-workflow: BaseWorkflow with human checkpoint")
    print("=" * 60)

    # Check if Temporal is available
    try:
        from temporalio.client import Client
    except ImportError:
        print("❌ temporalio not installed.")
        print("   Install with: pip install temporalio")
        return

    try:
        client = await Client.connect("localhost:7233")
        print("✅ Connected to Temporal dev server\n")
    except Exception as e:
        print(f"❌ Could not connect to Temporal: {e}")
        print("\nTo start Temporal locally:")
        print("  docker run -p 7233:7233 temporalio/auto-setup:1.22.0")
        return

    from datetime import timedelta

    result = await client.execute_workflow(
        DemoWorkflow.run,
        WorkflowEntity(
            entity_id="DEMO-001",
            tenant_id="demo-tenant",
            state={"step": "start"},
            metadata={},
        ),
        id="demo-workflow-001",
        task_queue="demo-queue",
        start_to_close_timeout=timedelta(seconds=30),
    )
    print(f"\n✅ Workflow result: {result}")


if __name__ == "__main__":
    asyncio.run(run_workflow())
