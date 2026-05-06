"""
Insurance Claims specialist agents — FraudDetectionAgent and CoverageComplianceAgent.

These agents run cross-examination on insurance claims:
- FraudDetectionAgent focuses on claim inconsistency patterns
- CoverageComplianceAgent focuses on policy terms and exclusions

Cross-examination: Fraud findings challenge Coverage analysis, and vice versa.
"""

from __future__ import annotations

import logging
from typing import Any

from agentic_core.primitives.audit_agents import (
    BaseSpecialistAgent,
    AuditConfig,
    AuditFinding,
    FallbackStrategy,
)

logger = logging.getLogger(__name__)


class FraudDetectionAgent(BaseSpecialistAgent):
    """
    Specialist agent for detecting insurance fraud patterns.

    Flags:
    - SUSPICIOUS_TIMING: Claims filed suspiciously quickly after policy start
    - INFLATED_ESTIMATE: Repair estimates significantly above market
    - PRIOR_CLAIM_PATTERN: Multiple similar claims in recent history
    - INCONSISTENT_ACCOUNT: Description doesn't match evidence
    """

    async def _run_reasoning_loop(self, context: dict) -> AuditFinding:
        claim_id = context.get("claim_id", "unknown")
        claim_data = context.get("payload", {})

        prompt = f"""Analyze insurance claim {claim_id} for fraud indicators.

Claim data: {claim_data}

Evaluate the following fraud risk factors:
1. SUSPICIOUS_TIMING: Filed within 30 days of policy start?
2. INFLATED_ESTIMATE: Repair estimate > 20% above market average?
3. PRIOR_CLAIM_PATTERN: Multiple similar claims in past 24 months?
4. INCONSISTENT_ACCOUNT: Description contradicts physical evidence?

Respond with JSON: {{
    "risk_score": 0-100,
    "confidence": 0.0-1.0,
    "summary": "...",
    "flags": ["SUSPICIOUS_TIMING", "INFLATED_ESTIMATE", etc.]
}}"""

        result = await self._call_llm_json(prompt)

        return AuditFinding(
            agent_name=self.config.agent_name,
            risk_score=result.get("risk_score", 50),
            confidence=result.get("confidence", 0.5),
            summary=result.get("summary", "No summary available"),
            flags=result.get("flags", []),
            raw_reasoning=str(result),
        )


class CoverageComplianceAgent(BaseSpecialistAgent):
    """
    Specialist agent for verifying policy coverage and compliance.

    Flags:
    - EXCLUSION_APPLIES: Policy exclusion applies to this claim type
    - COVERAGE_LIMIT_EXCEEDED: Claim amount exceeds policy limit
    - DOCUMENTATION_INCOMPLETE: Required documentation not provided
    - JURISDICTIONAL_ISSUE: Claim filed outside covered jurisdiction
    """

    async def _run_reasoning_loop(self, context: dict) -> AuditFinding:
        claim_id = context.get("claim_id", "unknown")
        claim_data = context.get("payload", {})
        primary_audit = context.get("primary_audit", {})

        prompt = f"""Analyze insurance claim {claim_id} for coverage compliance.

Claim data: {claim_data}

Primary audit (fraud detection) findings:
- Risk score: {primary_audit.get("risk_score", "N/A")}
- Flags: {", ".join(primary_audit.get("flags", [])) or "None"}

Evaluate the following coverage factors:
1. EXCLUSION_APPLIES: Does any policy exclusion apply to this claim type?
2. COVERAGE_LIMIT_EXCEEDED: Is claim amount within policy limits?
3. DOCUMENTATION_INCOMPLETE: Are all required documents provided?
4. JURISDICTIONAL_ISSUE: Is the incident within covered jurisdiction?

Respond with JSON: {{
    "risk_score": 0-100,
    "confidence": 0.0-1.0,
    "summary": "...",
    "flags": ["EXCLUSION_APPLIES", "COVERAGE_LIMIT_EXCEEDED", etc.]
}}"""

        result = await self._call_llm_json(prompt)

        return AuditFinding(
            agent_name=self.config.agent_name,
            risk_score=result.get("risk_score", 50),
            confidence=result.get("confidence", 0.5),
            summary=result.get("summary", "No summary available"),
            flags=result.get("flags", []),
            raw_reasoning=str(result),
        )


FRAUD_DETECTION_CONFIG = AuditConfig(
    agent_name="fraud_detection",
    system_prompt="You are an insurance fraud detection specialist.",
    max_iterations=5,
    risk_weight=1.2,
    fallback_strategy=FallbackStrategy.CONSERVATIVE,
)

COVERAGE_COMPLIANCE_CONFIG = AuditConfig(
    agent_name="coverage_compliance",
    system_prompt="You are an insurance policy coverage compliance specialist.",
    max_iterations=5,
    risk_weight=1.0,
    fallback_strategy=FallbackStrategy.CONSERVATIVE,
)
