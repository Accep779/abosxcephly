"""
simple-audit — two BaseSpecialistAgent instances running cross-examination.

Run: python simple_audit.py
Requires: ANTHROPIC_API_KEY environment variable

For local monorepo development, ensure shared/py is in your PYTHONPATH:
    export PYTHONPATH=$(pwd)/../../shared/py:$PYTHONPATH
"""

import asyncio
import os
import sys
from pathlib import Path

# For local development, add the monorepo shared/py to the path
# so examples use the source primitives directly
_MONOREPO_SHARED_PY = Path(__file__).resolve().parents[4] / "shared" / "py"
if _MONOREPO_SHARED_PY.exists() and str(_MONOREPO_SHARED_PY.parent) not in sys.path:
    sys.path.insert(0, str(_MONOREPO_SHARED_PY.parent))

from audit_agents.base_agent import BaseSpecialistAgent, run_cross_examination
from audit_agents.types import AuditConfig, AuditFinding


class FinancialAgent(BaseSpecialistAgent):
    """Financial due diligence specialist agent."""

    async def _run_reasoning_loop(self, context: dict) -> AuditFinding:
        entity_id = context.get("entity_id", "unknown")
        payload = context.get("payload", {})

        prompt = f"""Analyze the following entity {entity_id} for financial risk.

Data: {payload}

Respond with JSON: {{"risk_score": 0-100, "confidence": 0.0-1.0, "summary": "...", "flags": ["flag1", "flag2"]}}"""

        result = await self._call_llm_json(prompt)

        return AuditFinding(
            agent_name=self.config.agent_name,
            risk_score=result.get("risk_score", 50),
            confidence=result.get("confidence", 0.5),
            summary=result.get("summary", "No summary available"),
            flags=result.get("flags", []),
            raw_reasoning=str(result),
        )


class LegalAgent(BaseSpecialistAgent):
    """Legal compliance specialist agent."""

    async def _run_reasoning_loop(self, context: dict) -> AuditFinding:
        entity_id = context.get("entity_id", "unknown")
        payload = context.get("payload", {})

        prompt = f"""Analyze the following entity {entity_id} for legal/compliance risk.

Data: {payload}

Respond with JSON: {{"risk_score": 0-100, "confidence": 0.0-1.0, "summary": "...", "flags": ["flag1", "flag2"]}}"""

        result = await self._call_llm_json(prompt)

        return AuditFinding(
            agent_name=self.config.agent_name,
            risk_score=result.get("risk_score", 50),
            confidence=result.get("confidence", 0.5),
            summary=result.get("summary", "No summary available"),
            flags=result.get("flags", []),
            raw_reasoning=str(result),
        )


async def main():
    print("=" * 60)
    print("simple-audit: Two specialist agents cross-examining a document")
    print("=" * 60)

    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        print("❌ ANTHROPIC_API_KEY environment variable not set.")
        print("   Set it with: export ANTHROPIC_API_KEY=sk-...")
        return

    try:
        from adapters.anthropic import AnthropicAdapter
    except ImportError:
        print("❌ Anthropic adapter not available.")
        print("   Install with: pip install agentic-core[anthropic]")
        return

    llm = AnthropicAdapter(api_key=api_key)

    financial_agent = FinancialAgent(
        config=AuditConfig(
            agent_name="financial",
            system_prompt="You are a financial due diligence specialist.",
        ),
        llm_client=llm,
    )

    legal_agent = LegalAgent(
        config=AuditConfig(
            agent_name="legal",
            system_prompt="You are a legal compliance specialist.",
        ),
        llm_client=llm,
    )

    context = {
        "entity_id": "COMPANY-123",
        "payload": {
            "revenue": 5_000_000,
            "debt": 2_000_000,
            "has_legal_notices": False,
            "has_regulatory_filings": True,
        },
    }

    print("\n📋 Running cross-examination...\n")

    result = await run_cross_examination(
        primary_agent=financial_agent,
        challenger_agent=legal_agent,
        context=context,
    )

    print(f"Primary agent: {result.primary.agent_name}")
    print(f"  Risk score: {result.primary.risk_score}")
    print(f"  Confidence: {result.primary.confidence}")
    print(f"  Summary: {result.primary.summary}")
    print(f"  Flags: {', '.join(result.primary.flags)}")

    print(f"\nChallenger agent: {result.challenger.agent_name}")
    print(f"  Risk score: {result.challenger.risk_score}")
    print(f"  Confidence: {result.challenger.confidence}")
    print(f"  Summary: {result.challenger.summary}")
    print(f"  Flags: {', '.join(result.challenger.flags)}")

    print(f"\n{'=' * 60}")
    print(f"Consensus risk score: {result.consensus_risk}")
    if result.unresolved_conflicts:
        print(f"Unresolved conflicts ({len(result.unresolved_conflicts)}):")
        for conflict in result.unresolved_conflicts:
            print(f"  ⚠️  {conflict}")
    else:
        print("No unresolved conflicts.")


if __name__ == "__main__":
    asyncio.run(main())
