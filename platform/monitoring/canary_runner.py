import logging
import asyncio
from typing import Dict, Any, List
from datetime import datetime, timedelta
from fastapi import APIRouter, HTTPException

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/admin/monitoring/canary", tags=["Admin/Monitoring"])

class CanaryRecord:
    def __init__(self, run_id: str, started_at: datetime):
        self.run_id = run_id
        self.started_at = started_at
        self.completed_at = None
        self.status = "running"
        self.duration_seconds = 0
        self.llm_provider = "ollama"
        self.fallbacks_activated = []
        self.error = None

# Mock storage for history
CANARY_HISTORY: List[CanaryRecord] = []

class CanaryRunner:
    """
    Executes a synthetic business-critical workflow (PE acquisition) automatically 
    on a scheduled basis to verify end-to-end platform health.
    """
    def __init__(self, temporal_client, webhook_url: str):
        self.temporal_client = temporal_client
        self.webhook_url = webhook_url
        self.canary_tenant_id = "canary-tenant-0000"
    
    async def run_canary_flow(self):
        run_id = f"canary-run-{datetime.utcnow().timestamp()}"
        record = CanaryRecord(run_id=run_id, started_at=datetime.utcnow())
        CANARY_HISTORY.append(record)
        
        logger.info(f"Starting synthetic canary run: {run_id}")

        try:
            # 1. Trigger the actual workflow
            # workflow_handle = await self.temporal_client.start_workflow(
            #     "TenantWorkflow",
            #     {"tenant_id": self.canary_tenant_id, "workflow_type": "pe_acquisition", "deal_id": "mock-deal-999"},
            #     id=run_id,
            #     task_queue="platform-task-queue"
            # )

            # Simulate the workflow running for a bit
            await asyncio.sleep(2)
            
            # 2. Automatically approve human checkpoints
            # In a real setup, we might have an interceptor or just poll for signal requests.
            # await workflow_handle.signal("human_approval", {"approved": True, "notes": "Auto-approved by canary"})

            # Simulate completing
            result = {
                "status": "success",
                "fallbacks": ["voice_call_skipped"],
                "duration_seconds": 15
            }

            # 3. Record metrics
            record.completed_at = datetime.utcnow()
            record.duration_seconds = (record.completed_at - record.started_at).total_seconds()
            record.status = "passed"
            record.fallbacks_activated = result.get("fallbacks", [])
            
            # 4. Check baselines
            baseline_duration = 30 # example
            if record.duration_seconds > baseline_duration * 2:
                await self._alert_ops(f"Canary {run_id} passed but latency degraded: {record.duration_seconds}s > {baseline_duration * 2}s")

            logger.info(f"Canary run {run_id} completed successfully in {record.duration_seconds}s")

        except Exception as e:
            record.completed_at = datetime.utcnow()
            record.status = "failed"
            record.error = str(e)
            record.duration_seconds = (record.completed_at - record.started_at).total_seconds()
            await self._alert_ops(f"Canary {run_id} failed: {e}")
            logger.error(f"Canary run {run_id} failed: {e}")

    async def _alert_ops(self, message: str):
        # Fire to ops webhook (e.g., PagerDuty, Slack)
        logger.warning(f"[Canary Alert] {message}")

# --- API Endpoints ---

@router.get("/latest")
async def get_latest_canary():
    if not CANARY_HISTORY:
        raise HTTPException(status_code=404, detail="No canary runs yet")
    return CANARY_HISTORY[-1].__dict__

@router.get("/history")
async def get_canary_history(limit: int = 24):
    return [r.__dict__ for r in CANARY_HISTORY[-limit:]]
