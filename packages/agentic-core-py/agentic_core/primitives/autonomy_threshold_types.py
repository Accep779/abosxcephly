"""
Types for the Autonomy Threshold service.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import List, Protocol, runtime_checkable


@runtime_checkable
class TelemetryStore(Protocol):
    """
    Injection interface for the threshold's data source.
    Implement this to connect to any storage backend.
    """
    async def get_approved_scores(self, tenant_id: str, limit: int) -> List[float]:
        """Return the most recent approved risk scores for a tenant."""
        ...

    async def record_decision(self, tenant_id: str, score: float, approved: bool) -> None:
        """Record a human approval/rejection decision."""
        ...


@dataclass
class ThresholdConfig:
    """Configuration for the threshold computation."""
    cold_start_value: float = 25.0
    min_clamp: float = 10.0
    max_clamp: float = 40.0
    min_decisions_before_adapting: int = 10
    history_limit: int = 50


class ThresholdSource(str, Enum):
    """How the threshold was determined."""
    COLD_START = "cold_start"
    COMPUTED = "computed"


@dataclass
class ThresholdExplanation:
    """Detailed result from threshold computation."""
    threshold: float
    source: ThresholdSource
    decision_count: int
    confidence: str  # 'low', 'medium', 'high'
    decisions_needed_to_adapt: int
