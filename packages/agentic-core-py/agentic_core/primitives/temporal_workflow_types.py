"""
Shared types for the Temporal workflow scaffold.

All types are generic — no PE-specific or domain-specific references.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional, TypedDict


class WorkflowEntity(TypedDict):
    """Generic entity that a workflow operates on."""
    entity_id: str
    tenant_id: str
    state: Dict[str, Any]
    metadata: Dict[str, Any]


class WorkflowSignal(TypedDict, total=False):
    """Generic workflow signal payload."""
    signal_name: str
    tenant_id: str
    payload: Dict[str, Any]


class HumanApprovalSignal(TypedDict, total=False):
    """Signal for human approval checkpoints."""
    signal_name: str  # defaults to 'human_approved'
    tenant_id: str
    entity_id: str
    approved: bool
    reviewer: str
    notes: str


class WorkflowStatus(str, Enum):
    """Possible workflow execution statuses."""
    PENDING = "pending"
    RUNNING = "running"
    PAUSED = "paused"
    COMPLETED = "completed"
    FAILED = "failed"
    BLOCKED = "blocked"


@dataclass
class WorkflowResult:
    """Result of a workflow execution."""
    status: WorkflowStatus
    entity_id: str
    output: Dict[str, Any] = field(default_factory=dict)
    error: Optional[str] = None
    completed_at: Optional[datetime] = None


@dataclass
class RetryPolicy:
    """Retry policy for activities."""
    maximum_attempts: int = 3
    initial_interval_seconds: float = 1.0
    backoff_coefficient: float = 2.0
    maximum_interval_seconds: float = 60.0


@dataclass
class WorkflowConfig:
    """Configuration for a workflow instance."""
    tenant_id: str
    max_duration_days: int = 60
    activities: List[str] = field(default_factory=list)
    human_checkpoint_activities: List[str] = field(default_factory=list)
    retry_policy: RetryPolicy = field(default_factory=RetryPolicy)
    timeouts: Dict[str, int] = field(default_factory=lambda: {
        "default_activity_timeout_seconds": 30,
        "long_activity_timeout_seconds": 300,
        "signal_wait_timeout_days": 30,
    })
