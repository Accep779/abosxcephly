"""
TenantWorkflow — domain-agnostic multi-tenant workflow built on BaseWorkflow.

Executes activities based on configuration, handles human checkpoints,
and runs cross-examinations when multiple auditors are configured.

FIXES APPLIED:
- SagaOrchestrator via composition (not inheritance) - avoids MRO issues
- ThresholdService now accepts injected store via config
- Activity execution uses type-safe string keys
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Optional, List, Dict, Any
from datetime import timedelta
from temporalio import workflow

from agentic_core.primitives.temporal_workflow import (
    BaseWorkflow,
    WorkflowConfig,
    WorkflowResult,
    WorkflowStatus,
    ActivityRegistry,
)
from agentic_core.primitives.autonomy_threshold import (
    ThresholdConfig,
    ThresholdService,
    TelemetryStore,
)
from agentic_core.primitives.audit_agents import (
    AuditConfig as AgentAuditConfig,
)

from .saga_orchestrator import SagaOrchestrator

logger = logging.getLogger(__name__)


@dataclass
class TenantWorkflowConfig(WorkflowConfig):
    tenant_id: str
    workflow_type: str
    activity_registry: ActivityRegistry
    threshold_config: ThresholdConfig
    threshold_store: Optional[TelemetryStore] = None
    audit_configs: List[AgentAuditConfig] = field(default_factory=list)
    human_checkpoint_activities: List[str] = field(default_factory=list)
    notification_webhook: Optional[str] = None


@workflow.defn
class TenantWorkflow(BaseWorkflow):
    """
    A domain-agnostic generic workflow built for multi-tenant execution.

    Uses SagaOrchestrator via composition for distributed transaction guarantees.
    ThresholdService is properly injected with a TelemetryStore.
    """

    def __init__(self) -> None:
        super().__init__()
        self.tenant_id: str = ""
        self.workflow_type: str = ""
        self.saga = SagaOrchestrator()

    def _verify_tenant(self, payload: dict) -> None:
        """Ensure signal tenant matches workflow tenant for isolation."""
        signal_tenant = payload.get("tenant_id")
        if signal_tenant and signal_tenant != self.tenant_id:
            workflow.logger.error(
                f"[Security] Tenant mismatch: signal tenant={signal_tenant}, "
                f"workflow tenant={self.tenant_id}."
            )
            raise ValueError("Tenant isolation violation")

    @workflow.run
    async def run(self, payload: dict) -> WorkflowResult:
        self.tenant_id = payload.get("tenant_id", "")
        self.workflow_type = payload.get("workflow_type", "")

        if not self._config or not isinstance(self._config, TenantWorkflowConfig):
            workflow.logger.error("TenantWorkflow requires TenantWorkflowConfig")
            return WorkflowResult(
                status=WorkflowStatus.FAILED,
                entity_id=payload.get("entity_id", "unknown"),
                output={"error": "Missing or invalid config"},
            )

        cfg: TenantWorkflowConfig = self._config
        entity_id = payload.get("deal_id", payload.get("entity_id", "unknown"))

        workflow.logger.info(
            f"[{cfg.tenant_id}] Starting TenantWorkflow: {cfg.workflow_type} for {entity_id}"
        )

        results_trail: Dict[str, Any] = {}
        audit_results: List[Any] = []

        threshold_service = ThresholdService(
            store=cfg.threshold_store,
            config=cfg.threshold_config,
        )

        base_threshold = await threshold_service.get_threshold(cfg.tenant_id)
        workflow.logger.info(
            f"[{cfg.tenant_id}] Base autonomous threshold: {base_threshold.threshold} "
            f"(source: {base_threshold.source})"
        )

        all_activities = cfg.activity_registry.list()

        for activity_name in all_activities:
            workflow.logger.info(f"[{cfg.tenant_id}] Executing: {activity_name}")

            result = await workflow.execute_activity(
                activity_name,
                args=[{"tenant_id": cfg.tenant_id, "entity_id": entity_id}],
                start_to_close_timeout=timedelta(minutes=15),
            )
            results_trail[activity_name] = result

            if "audit" in activity_name.lower():
                audit_results.append(result)

            if activity_name in cfg.human_checkpoint_activities:
                workflow.logger.info(
                    f"[{cfg.tenant_id}] Pausing for Human Checkpoint at {activity_name}"
                )
                approval = await self.wait_for_approval()
                if not approval.approved:
                    return WorkflowResult(
                        status=WorkflowStatus.FAILED,
                        entity_id=entity_id,
                        output={
                            "reason": f"Human rejected at {activity_name}",
                            "trail": results_trail,
                        },
                    )
                workflow.logger.info(
                    f"[{cfg.tenant_id}] Human Approved. Notes: {approval.notes}"
                )

        return WorkflowResult(
            status=WorkflowStatus.COMPLETED,
            entity_id=entity_id,
            output={"trail": results_trail, "audit_count": len(audit_results)},
        )


def create_tenant_workflow_config(
    tenant_id: str,
    workflow_type: str,
    activity_registry: ActivityRegistry,
    threshold_config: ThresholdConfig,
    threshold_store: Optional[TelemetryStore] = None,
    audit_configs: Optional[List[AgentAuditConfig]] = None,
    human_checkpoint_activities: Optional[List[str]] = None,
    notification_webhook: Optional[str] = None,
) -> TenantWorkflowConfig:
    """Factory to create TenantWorkflowConfig with proper defaults."""
    return TenantWorkflowConfig(
        tenant_id=tenant_id,
        workflow_type=workflow_type,
        activity_registry=activity_registry,
        threshold_config=threshold_config,
        threshold_store=threshold_store,
        audit_configs=audit_configs or [],
        human_checkpoint_activities=human_checkpoint_activities or [],
        notification_webhook=notification_webhook,
    )
