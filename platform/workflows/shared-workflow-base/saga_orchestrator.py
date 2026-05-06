"""
SagaOrchestrator — composition-based saga pattern for Temporal workflows.

FIXED from mixin-based inheritance which causes MRO issues with @workflow.defn.

Usage:
    from agentic_core.platform.workflows.shared_workflow_base.saga_orchestrator import SagaOrchestrator

    @workflow.defn
    class MyWorkflow(BaseWorkflow):
        def __init__(self):
            super().__init__()
            self.saga = SagaOrchestrator()

        @workflow.run
        async def run(self, payload):
            saga = self.saga

            # Use execute_with_saga_compensation instead of direct activity execution
            result = await saga.execute_with_compensation(
                workflow=self,
                activity_fn=my_activity,
                compensation_fn=my_compensation,
                *args
            )

            return result

        async def rollback(self):
            await self.saga.rollback()
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any, Callable, Awaitable

logger = logging.getLogger(__name__)


@dataclass
class CompensationRecord:
    """Records an activity execution and its compensation for saga rollback."""

    activity_name: str
    compensation_fn: Callable[..., Awaitable[Any]]
    args: tuple
    kwargs: dict


class SagaOrchestrator:
    """
    Composition-based saga orchestrator.

    Wraps saga behavior in a standalone class that workflows compose with
    rather than inherit from. Avoids MRO issues with Temporal's @workflow.defn.

    Example:
        @workflow.defn
        class OrderWorkflow(BaseWorkflow):
            def __init__(self):
                super().__init__()
                self.saga = SagaOrchestrator()

            @workflow.run
            async def run(self, payload):
                # Execute with automatic compensation registration
                order = await self.saga.execute_with_compensation(
                    workflow=self,
                    activity_fn=create_order,
                    compensation_fn=cancel_order,
                    order_id=payload["order_id"]
                )

                payment = await self.saga.execute_with_compensation(
                    workflow=self,
                    activity_fn=charge_payment,
                    compensation_fn=refund_payment,
                    order_id=order.id
                )

                return {"order": order, "payment": payment}

            @workflow.signal
            async def on_rollback(self):
                await self.saga.rollback()
    """

    def __init__(self) -> None:
        self.compensation_stack: list[CompensationRecord] = []

    async def execute_with_compensation(
        self,
        workflow: Any,
        activity_fn: Callable[..., Awaitable[Any]],
        compensation_fn: Callable[..., Awaitable[Any]],
        *args,
        **kwargs,
    ) -> Any:
        """
        Execute an activity with saga-style compensation registration.

        If the activity succeeds, its compensation is registered on the stack.
        If a later activity fails, call rollback() to execute compensations in LIFO order.

        Args:
            workflow: The Temporal workflow context (pass `self` from your workflow)
            activity_fn: The activity function to execute
            compensation_fn: The compensation activity to run on rollback
            *args, **kwargs: Arguments passed to both activity and compensation

        Returns:
            The result of the activity execution
        """
        activity_name = getattr(activity_fn, "__name__", str(activity_fn))

        logger.info(f"[Saga] Executing: {activity_name}")

        timeout = kwargs.pop("timeout", None)

        result = await workflow.execute_activity(
            activity_fn,
            args=list(args),
            start_to_close_timeout=timeout,
            **kwargs,
        )

        self.compensation_stack.append(
            CompensationRecord(
                activity_name=activity_name,
                compensation_fn=compensation_fn,
                args=args,
                kwargs=kwargs,
            )
        )

        logger.info(
            f"[Saga] Activity succeeded, compensation registered: {activity_name} "
            f"(stack depth: {len(self.compensation_stack)})"
        )

        return result

    async def rollback(self) -> None:
        """
        Execute all registered compensation activities in LIFO order.

        Called automatically on workflow failure, or explicitly via signal.
        Logs failures but continues rolling back remaining compensations.
        """
        logger.info(
            f"[Saga] Rolling back {len(self.compensation_stack)} compensation(s)..."
        )

        while self.compensation_stack:
            record = self.compensation_stack.pop()

            try:
                logger.info(f"[Saga] Running compensation: {record.activity_name}")

                await record.compensation_fn(
                    *record.args,
                    **record.kwargs,
                )

                logger.info(f"[Saga] Compensation succeeded: {record.activity_name}")

            except Exception as e:
                logger.error(
                    f"[Saga] Compensation failed for {record.activity_name}: {e}. "
                    f"Continuing with remaining compensations..."
                )

        logger.info("[Saga] Rollback complete.")

    @property
    def stack_depth(self) -> int:
        """Returns the number of registered compensations."""
        return len(self.compensation_stack)

    def clear(self) -> None:
        """Clear the compensation stack without executing compensations."""
        self.compensation_stack.clear()


# Pre-defined compensation activity pairs for common patterns
# These are string keys that will be looked up at runtime from the activity registry

PE_COMPENSATION_PAIRS = {
    "generate_and_send_nda": "void_docusign_envelope",
    "trigger_seller_call": "terminate_livekit_room",
    "trigger_financial_audit": "archive_audit_result",
    "trigger_legal_audit": "archive_audit_result",
}


INSURANCE_COMPENSATION_PAIRS = {
    "receive_claim_intake": "close_claim_intake",
    "assign_adjuster": "unassign_adjuster",
    "request_supporting_documents": "cancel_document_request",
    "process_settlement": "reverse_settlement",
    "notify_policyholder": None,  # No compensation needed - final step
}


def get_compensation_activity(activity_name: str, domain: str = "pe") -> str | None:
    """
    Look up the compensation activity for a given activity name.

    Args:
        activity_name: The activity to compensate
        domain: 'pe' for PE acquisition, 'insurance' for insurance claims

    Returns:
        The compensation activity name, or None if no compensation needed
    """
    if domain == "pe":
        return PE_COMPENSATION_PAIRS.get(activity_name)
    elif domain == "insurance":
        return INSURANCE_COMPENSATION_PAIRS.get(activity_name)
    return None
