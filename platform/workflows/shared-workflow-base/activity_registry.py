"""
Type-safe activity enums for workflow verticals.

FIXES:
- Replaces string-based activity names with Enum values
- Provides compile-time safety and IDE autocomplete
- Each workflow vertical has its own Enum

Usage:
    from agentic_core.platform.workflows.shared_workflow_base.activity_registry import (
        PEActivities,
        InsuranceActivities,
        type_safe_execute,
    )

    # In workflow:
    result = await type_safe_execute(
        workflow,
        PEActivities.RUN_FINANCIAL_AUDIT,
        payload
    )
"""

from __future__ import annotations

from enum import Enum
from typing import Any, Callable, Awaitable, TypeVar, Generic
from temporalio import workflow

T = TypeVar("T")


class PEActivities(str, Enum):
    """
    PE Acquisition workflow activities.

    Maps 1:1 to the activities in /platform/workflows/pe-acquisition/activities.py
    """

    SEED_DEAL = "seed_deal"
    QUALIFY_SELLER = "qualify_seller"
    GENERATE_AND_SEND_NDA = "generate_and_send_nda"
    TRIGGER_SELLER_CALL = "trigger_seller_call"
    TRIGGER_FINANCIAL_AUDIT = "trigger_financial_audit"
    TRIGGER_LEGAL_AUDIT = "trigger_legal_audit"
    HUMAN_APPROVAL_CHECKPOINT = "human_approval_checkpoint"
    PROCESS_FUND_TRANSFER = "process_fund_transfer"
    RETAIL_MATCHMAKING = "retail_matchmaking"
    VOID_DOCUSIGN_ENVELOPE = "void_docusign_envelope"
    TERMINATE_LIVEKIT_ROOM = "terminate_livekit_room"
    ARCHIVE_AUDIT_RESULT = "archive_audit_result"


class InsuranceActivities(str, Enum):
    """
    Insurance Claims workflow activities.

    Maps 1:1 to the activities in /platform/workflows/insurance-claims/activities.py
    """

    RECEIVE_CLAIM_INTAKE = "receive_claim_intake"
    ASSIGN_ADJUSTER = "assign_adjuster"
    REQUEST_SUPPORTING_DOCUMENTS = "request_supporting_documents"
    RUN_FRAUD_DETECTION_AUDIT = "run_fraud_detection_audit"
    RUN_COVERAGE_COMPLIANCE_AUDIT = "run_coverage_compliance_audit"
    HUMAN_CLAIMS_REVIEW = "human_claims_review"
    PROCESS_SETTLEMENT = "process_settlement"
    NOTIFY_POLICYHOLDER = "notify_policyholder"
    CLOSE_CLAIM_INTAKE = "close_claim_intake"
    UNASSIGN_ADJUSTER = "unassign_adjuster"
    CANCEL_DOCUMENT_REQUEST = "cancel_document_request"
    REVERSE_SETTLEMENT = "reverse_settlement"


class WorkflowActivities(str, Enum):
    """
    Generic platform workflow activities shared across verticals.
    """

    COMPACT_SESSION_HISTORY = "compact_session_history"
    SEND_NOTIFICATION = "send_notification"
    ARCHIVE_ENTITY = "archive_entity"


ActivityEnum = PEActivities | InsuranceActivities | WorkflowActivities


def get_activity_string(activity: ActivityEnum) -> str:
    """Get the string value of an activity enum."""
    return activity.value


async def type_safe_execute(
    workflow: Any,
    activity: ActivityEnum,
    *args,
    timeout_minutes: int = 15,
    **kwargs,
) -> Any:
    """
    Execute a Temporal activity with type-safe enum activity name.

    Args:
        workflow: The Temporal workflow context (pass `self`)
        activity: The activity enum value
        *args: Positional arguments to pass to the activity
        timeout_minutes: Activity timeout in minutes
        **kwargs: Keyword arguments to pass to the activity

    Returns:
        The activity result

    Example:
        result = await type_safe_execute(
            self,
            PEActivities.TRIGGER_FINANCIAL_AUDIT,
            {"tenant_id": "t1", "entity_id": "e1"}
        )
    """
    from datetime import timedelta

    return await workflow.execute_activity(
        activity.value,
        args=list(args),
        start_to_close_timeout=timedelta(minutes=timeout_minutes),
        **kwargs,
    )


class TypeSafeActivityRegistry:
    """
    Activity registry that uses enums instead of strings.

    Provides type safety and IDE autocomplete for activity names.

    Example:
        registry = TypeSafeActivityRegistry()

        registry.register(PEActivities.SEED_DEAL, seed_deal_activity_fn)
        registry.register(PEActivities.TRIGGER_FINANCIAL_AUDIT, financial_audit_fn)

        # Get type-safe
        fn = registry.get(PEActivities.TRIGGER_FINANCIAL_AUDIT)
        await fn({"tenant_id": "t1", "entity_id": "e1"})

        # List all
        for activity in registry.list():
            print(activity.name, activity.value)
    """

    def __init__(self) -> None:
        self._activities: dict[str, Callable[..., Awaitable[Any]]] = {}

    def register(
        self,
        activity: ActivityEnum,
        fn: Callable[..., Awaitable[Any]],
    ) -> None:
        """Register an activity function with a type-safe enum key."""
        self._activities[activity.value] = fn

    def get(self, activity: ActivityEnum) -> Callable[..., Awaitable[Any]] | None:
        """Get an activity function by enum."""
        return self._activities.get(activity.value)

    def has(self, activity: ActivityEnum) -> bool:
        """Check if an activity is registered."""
        return activity.value in self._activities

    def list(self) -> list[ActivityEnum]:
        """List all registered activity enums."""
        result = []
        for activity_value in self._activities.keys():
            try:
                result.append(ActivityEnum(activity_value))
            except ValueError:
                pass
        return result

    def list_strings(self) -> list[str]:
        """List all registered activity names as strings."""
        return list(self._activities.keys())

    def unregister(self, activity: ActivityEnum) -> bool:
        """Unregister an activity. Returns True if it existed."""
        return self._activities.pop(activity.value, None) is not None


__all__ = [
    "PEActivities",
    "InsuranceActivities",
    "WorkflowActivities",
    "ActivityEnum",
    "get_activity_string",
    "type_safe_execute",
    "TypeSafeActivityRegistry",
]
