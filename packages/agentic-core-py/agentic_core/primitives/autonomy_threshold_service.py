"""
Adaptive Autonomy Threshold Service.

Determines the risk score threshold below which the system can
autonomously approve an entity without requiring human review.

Cold Start Strategy:
  - Default threshold = cold_start_value (safe floor, no history required)
  - Threshold adapts after min_decisions_before_adapting human decisions
  - Clamped to [min_clamp, max_clamp] to prevent runaway drift

All storage access is through the injected TelemetryStore protocol.
"""

from __future__ import annotations

import logging
from typing import List

from .autonomy_threshold_types import (
    TelemetryStore,
    ThresholdConfig,
    ThresholdExplanation,
    ThresholdSource,
)

logger = logging.getLogger(__name__)


class ThresholdService:
    """
    Wraps the adaptive threshold computation with an injected
    TelemetryStore and ThresholdConfig.

    Example:
        store = MyPostgresTelemetryStore()
        service = ThresholdService(store, ThresholdConfig(cold_start_value=25))
        result = await service.get_threshold("tenant-123")
        print(result.threshold, result.source)
    """

    def __init__(
        self,
        store: TelemetryStore,
        config: ThresholdConfig | None = None,
    ) -> None:
        self.store = store
        self.config = config or ThresholdConfig()

    async def get_threshold(self, tenant_id: str) -> ThresholdExplanation:
        """
        Returns the current autonomous approval threshold with explanation.

        Falls back to cold_start_value on any error.
        """
        try:
            scores = await self.store.get_approved_scores(
                tenant_id, self.config.history_limit
            )
            decision_count = len(scores)

            logger.info(
                f"[ThresholdService] Decisions recorded for {tenant_id}: {decision_count}"
            )

            if decision_count < self.config.min_decisions_before_adapting:
                return ThresholdExplanation(
                    threshold=self.config.cold_start_value,
                    source=ThresholdSource.COLD_START,
                    decision_count=decision_count,
                    confidence="low",
                    decisions_needed_to_adapt=max(
                        0, self.config.min_decisions_before_adapting - decision_count
                    ),
                )

            threshold = self._compute_from_history(scores)
            confidence = self._assess_confidence(decision_count)

            return ThresholdExplanation(
                threshold=threshold,
                source=ThresholdSource.COMPUTED,
                decision_count=decision_count,
                confidence=confidence,
                decisions_needed_to_adapt=0,
            )

        except Exception as e:
            logger.warning(
                f"[ThresholdService] Error computing threshold for {tenant_id}: {e}. "
                f"Falling back to cold-start default: {self.config.cold_start_value}"
            )
            return ThresholdExplanation(
                threshold=self.config.cold_start_value,
                source=ThresholdSource.COLD_START,
                decision_count=0,
                confidence="low",
                decisions_needed_to_adapt=self.config.min_decisions_before_adapting,
            )

    async def record_decision(
        self, tenant_id: str, score: float, approved: bool
    ) -> None:
        """Record a human decision for future threshold adaptation."""
        await self.store.record_decision(tenant_id, score, approved)

    def _compute_from_history(self, scores: List[float]) -> float:
        """
        Compute adaptive threshold from median of approved risk scores.
        Clamped to [min_clamp, max_clamp].
        """
        if not scores:
            return self.config.cold_start_value

        sorted_scores = sorted(scores)
        mid = len(sorted_scores) // 2

        if len(sorted_scores) % 2 == 0:
            median = (sorted_scores[mid - 1] + sorted_scores[mid]) / 2
        else:
            median = sorted_scores[mid]

        clamped = max(self.config.min_clamp, min(self.config.max_clamp, median))
        return clamped

    def _assess_confidence(self, decision_count: int) -> str:
        """Assess confidence level based on number of decisions."""
        if decision_count < 20:
            return "low"
        elif decision_count < 50:
            return "medium"
        return "high"
