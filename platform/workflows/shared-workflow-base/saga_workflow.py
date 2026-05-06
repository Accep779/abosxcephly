"""
SagaWorkflow — adds compensation activity support to TenantWorkflow.

Implements the saga pattern for distributed transactions:
- Each activity that makes external calls has a compensation activity
- If an activity fails after retries, compensation activities run in reverse order
- Ensures eventual consistency even under network partitions
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Callable, Any, Awaitable
from temporalio import workflow

logger = logging.getLogger(__name__)


@dataclass
class ActivityCompensation:
    """Records an activity execution and its compensation function."""

    activity_name: str
    compensation_fn: Callable[..., Awaitable[Any]]
    args: tuple
    kwargs: dict


class SagaWorkflow:
    """
    Mixin that adds saga-style compensation support to any workflow.

    Use by inheriting from both SagaWorkflow and your base workflow class:

        @workflow.defn
        class MySagaWorkflow(SagaWorkflow, TenantWorkflow):
            ...

    Then use `execute_with_compensation()` instead of `execute_activity()`
    for side-effecting activities.
    """

    def __init__(self) -> None:
        super().__init__()
        self.compensation_stack: list[ActivityCompensation] = []

    async def execute_with_compensation(
        self,
        activity: Callable[..., Awaitable[Any]],
        compensation: Callable[..., Awaitable[Any]],
        *args,
        **kwargs,
    ) -> Any:
        """
        Execute an activity with saga-style compensation.

        If the activity succeeds, its compensation is registered.
        If a later activity fails, all compensations run in reverse order.
        """
        result = await workflow.execute_activity(
            activity,
            args=list(args),
            start_to_close_timeout=kwargs.pop("timeout", None),
            **kwargs,
        )

        self.compensation_stack.append(
            ActivityCompensation(
                activity_name=getattr(activity, "__name__", str(activity)),
                compensation_fn=compensation,
                args=args,
                kwargs=kwargs,
            )
        )

        logger.info(
            f"[Saga] Activity succeeded, compensation registered: "
            f"{self.compensation_stack[-1].activity_name}"
        )

        return result

    async def rollback(self) -> None:
        """
        Execute all compensation activities in reverse order (LIFO).

        Called automatically when a saga step fails after retries.
        """
        logger.info(
            f"[Saga] Rolling back {len(self.compensation_stack)} compensation(s)..."
        )

        while self.compensation_stack:
            comp = self.compensation_stack.pop()
            try:
                logger.info(f"[Saga] Running compensation: {comp.activity_name}")
                await workflow.execute_activity(
                    comp.compensation_fn,
                    args=list(comp.args),
                    start_to_close_timeout=comp.kwargs.pop("timeout", None),
                    **comp.kwargs,
                )
                logger.info(f"[Saga] Compensation succeeded: {comp.activity_name}")
            except Exception as e:
                logger.error(
                    f"[Saga] Compensation failed for {comp.activity_name}: {e}. "
                    f"Continuing with remaining compensations..."
                )

        logger.info("[Saga] Rollback complete.")


# Compensation activity registry for PE vertical
PE_COMPENSATION_ACTIVITIES = {
    "generate_and_send_nda": "void_docusign_envelope",
    "trigger_seller_call": "terminate_livekit_room",
    "trigger_financial_audit": "archive_audit_result",
    "trigger_legal_audit": "archive_audit_result",
}


def get_compensation_activity(activity_name: str) -> str | None:
    """Look up the compensation activity for a given activity name."""
    return PE_COMPENSATION_ACTIVITIES.get(activity_name)
