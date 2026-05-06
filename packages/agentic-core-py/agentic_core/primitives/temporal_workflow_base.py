"""
Base Temporal workflow scaffold.

Provides an abstract BaseWorkflow class that handles common patterns:
- Signal handling
- Human approval checkpoints
- Configurable timeouts
- Activity registry integration

All domain-specific logic is left to subclasses.
"""

from __future__ import annotations

import abc
import logging
from datetime import timedelta
from typing import Any, Dict, Optional

from temporalio import workflow
from temporalio.common import RetryPolicy as TemporalRetryPolicy

from .temporal_workflow_types import (
    HumanApprovalSignal,
    WorkflowConfig,
    WorkflowEntity,
    WorkflowResult,
    WorkflowSignal,
    WorkflowStatus,
)
from .temporal_workflow_activities import ActivityRegistry

logger = logging.getLogger(__name__)


class BaseWorkflow(abc.ABC):
    """
    Abstract base class for Temporal workflows.

    Subclasses implement `run()` with their domain-specific logic,
    using the provided `config` and `activity_registry` to execute
    activities without hardcoded imports.

    Example:
        @workflow.defn
        class MyWorkflow(BaseWorkflow):
            @workflow.run
            async def run(self, entity: WorkflowEntity) -> WorkflowResult:
                # Use self.config for timeouts
                timeout = timedelta(seconds=self.config.timeouts["default_activity_timeout_seconds"])

                # Execute activities by name
                result = await workflow.execute_activity(
                    "my_activity",
                    args=[entity["entity_id"]],
                    start_to_close_timeout=timeout,
                )

                return WorkflowResult(
                    status=WorkflowStatus.COMPLETED,
                    entity_id=entity["entity_id"],
                    output=result,
                )
    """

    def __init__(self) -> None:
        self._config: Optional[WorkflowConfig] = None
        self._pending_signals: list[WorkflowSignal] = []
        self._approval_received: bool = False
        self._approval_signal: Optional[HumanApprovalSignal] = None

    @property
    def config(self) -> WorkflowConfig:
        if self._config is None:
            raise RuntimeError("WorkflowConfig not set — call configure() first")
        return self._config

    def configure(self, config: WorkflowConfig) -> None:
        """Set the workflow configuration. Call this at the start of run()."""
        self._config = config

    @abc.abstractmethod
    async def run(self, entity: WorkflowEntity) -> WorkflowResult:
        """Execute the workflow. Subclasses must implement this."""
        ...

    @workflow.signal
    async def on_signal(self, signal: Dict[str, Any]) -> None:
        """Generic signal handler. Override for custom signal routing."""
        self._pending_signals.append(
            WorkflowSignal(
                signal_name=signal.get("signal_name", "unknown"),
                tenant_id=signal.get("tenant_id", ""),
                payload=signal.get("payload", {}),
            )
        )

    @workflow.signal
    async def on_human_approval(self, approval: Dict[str, Any]) -> None:
        """Human approval checkpoint signal handler."""
        self._approval_received = True
        self._approval_signal = HumanApprovalSignal(
            signal_name=approval.get("signal_name", "human_approved"),
            tenant_id=approval.get("tenant_id", ""),
            entity_id=approval.get("entity_id", ""),
            approved=approval.get("approved", False),
            reviewer=approval.get("reviewer", "unknown"),
            notes=approval.get("notes", ""),
        )

    async def wait_for_approval(
        self, timeout_days: Optional[int] = None
    ) -> HumanApprovalSignal:
        """
        Wait for a human approval signal. Blocks the workflow durably.

        Args:
            timeout_days: Max days to wait. Defaults to config signal_wait_timeout_days.

        Returns:
            The received HumanApprovalSignal.

        Raises:
            TimeoutError: If approval is not received within timeout.
        """
        days = timeout_days or self.config.timeouts.get("signal_wait_timeout_days", 30)

        if not await workflow.wait_condition(
            lambda: self._approval_received,
            timeout=timedelta(days=days),
        ):
            raise TimeoutError(f"Human approval not received within {days} days")

        assert self._approval_signal is not None
        result = self._approval_signal
        self._approval_received = False
        self._approval_signal = None
        return result

    def build_retry_policy(self) -> TemporalRetryPolicy:
        """Build a Temporal RetryPolicy from the workflow config."""
        rp = self.config.retry_policy
        return TemporalRetryPolicy(
            maximum_attempts=rp.maximum_attempts,
            initial_interval=timedelta(seconds=rp.initial_interval_seconds),
            backoff_coefficient=rp.backoff_coefficient,
            maximum_interval=timedelta(seconds=rp.maximum_interval_seconds),
        )
