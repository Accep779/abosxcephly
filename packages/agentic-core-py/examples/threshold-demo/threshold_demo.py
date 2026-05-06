"""
threshold-demo — ThresholdService simulating 15 human decisions,
showing how the threshold adapts from cold-start value toward computed median.

Run: python threshold_demo.py
Requires: REDIS_URL environment variable (defaults to redis://localhost:6379)
"""

import asyncio
import os
import sys
from pathlib import Path
import random

# Add monorepo shared/py to path for local development
_MONOREPO_SHARED_PY = Path(__file__).resolve().parents[4] / "shared" / "py"
if _MONOREPO_SHARED_PY.exists():
    sys.path.insert(0, str(_MONOREPO_SHARED_PY.parent))

from autonomy_threshold.threshold import ThresholdService
from autonomy_threshold.types import TelemetryStore


class InMemoryTelemetryStore(TelemetryStore):
    """Simple in-memory implementation of TelemetryStore for demo purposes."""

    def __init__(self) -> None:
        self._approved: dict[str, list[float]] = {}
        self._rejected: dict[str, list[float]] = {}

    async def get_approved_scores(self, tenant_id: str, limit: int) -> list[float]:
        return self._approved.get(tenant_id, [])[-limit:]

    async def record_decision(
        self, tenant_id: str, score: float, approved: bool
    ) -> None:
        if approved:
            self._approved.setdefault(tenant_id, []).append(score)
        else:
            self._rejected.setdefault(tenant_id, []).append(score)


async def main():
    print("=" * 60)
    print("threshold-demo: ThresholdService adaptation over 15 decisions")
    print("=" * 60)

    store = InMemoryTelemetryStore()
    service = ThresholdService(store)

    tenant_id = "demo-tenant"
    num_decisions = 15

    # Simulate a distribution of human approval decisions
    # In reality, human operators approve deals with scores clustered around 30-40
    # (conservative approvers) and reject deals with scores above their comfort zone
    approval_distribution = [25, 30, 28, 35, 32, 40, 38, 33, 29, 31, 36, 34, 37, 30, 35]

    print(f"\n📊 Simulating {num_decisions} human decisions...\n")
    print(
        f"{'Decision #':<12} {'Score':<8} {'Approved':<10} {'Threshold':<10} {'Source':<12} {'Confidence'}"
    )
    print("-" * 60)

    for i in range(num_decisions):
        score = approval_distribution[i]
        approved = score < 40  # humans approve scores below 40 in this demo

        # Get threshold BEFORE recording the new decision
        before = await service.get_threshold(tenant_id)
        print(
            f"{i + 1:<12} {score:<8.0f} {'✅' if approved else '❌':<10} "
            f"{before.threshold:<10.1f} {before.source.value:<12} {before.confidence}"
        )

        # Record this human decision
        await service.record_decision(tenant_id, score, approved)

        # Small delay to show progression
        await asyncio.sleep(0.05)

    print("-" * 60)

    # Final threshold
    final = await service.get_threshold(tenant_id)
    print(f"\n✅ Final threshold: {final.threshold}")
    print(f"   Source: {final.source.value}")
    print(f"   Based on {final.decision_count} decisions")
    print(f"   Confidence: {final.confidence}")

    if final.source.value == "computed":
        print(f"\n📈 Threshold adapted from cold-start (25.0) to {final.threshold:.1f}")
        print("   The system learned from human approval patterns.")
    else:
        print("\n⏳ Threshold still at cold-start value — not enough decisions yet.")


if __name__ == "__main__":
    asyncio.run(main())
