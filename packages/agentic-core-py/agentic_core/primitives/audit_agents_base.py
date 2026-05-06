"""
Generic base class for specialist audit agents.

Provides the reasoning loop structure, LLM interaction pattern,
and cross-examination orchestration — all domain-specific prompts,
heuristics, and SDK imports have been removed.
"""

from __future__ import annotations

import abc
import json
import logging
from typing import Any, Dict, List, Optional

from .audit_agents_types import (
    AuditConfig,
    AuditFinding,
    CrossExaminationResult,
    FallbackStrategy,
    LLMClient,
    LLMResponse,
    Message,
)

logger = logging.getLogger(__name__)


class BaseSpecialistAgent(abc.ABC):
    """
    Abstract base class for specialist audit agents.

    All LLM access is through the injected LLMClient protocol.
    No hardcoded provider SDKs (Anthropic, OpenAI, Ollama).

    Example:
        class SecurityAuditAgent(BaseSpecialistAgent):
            async def _run_reasoning_loop(self, context):
                prompt = f"Audit entity {context['entity_id']} for security risks."
                response = await self._call_llm(prompt)
                findings = json.loads(response)
                return AuditFinding(
                    agent_name=self.config.agent_name,
                    risk_score=findings["risk_score"],
                    confidence=0.8,
                    summary=findings["summary"],
                    flags=findings.get("flags", []),
                )
    """

    def __init__(
        self,
        config: AuditConfig,
        llm_client: Optional[LLMClient] = None,
    ):
        self.config = config
        self._llm_client = llm_client
        self.logger = logging.getLogger(f"audit_agents.{config.agent_name}")

    def set_llm_client(self, client: LLMClient) -> None:
        """Set or replace the LLM client at runtime."""
        self._llm_client = client

    async def execute_brief(self, context: Dict[str, Any]) -> AuditFinding:
        """
        Execute an audit brief. Returns structured findings.

        Falls back based on config.fallback_strategy if LLM is unavailable.
        """
        self.logger.info(f"Executing audit: {context.get('objective', 'No objective')}")

        try:
            return await self._run_reasoning_loop(context)
        except Exception as e:
            self.logger.error(f"Reasoning loop failed: {e}")

            if self.config.fallback_strategy == FallbackStrategy.RAISE_ERROR:
                raise

            return self._get_fallback_finding(str(e))

    @abc.abstractmethod
    async def _run_reasoning_loop(self, context: Dict[str, Any]) -> AuditFinding:
        """Domain-specific reasoning logic. Subclasses must implement."""
        ...

    async def _call_llm(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        max_tokens: int = 1024,
    ) -> str:
        """Call the LLM via the injected client."""
        if not self._llm_client:
            raise RuntimeError(
                f"No LLM client configured for agent {self.config.agent_name}"
            )

        messages = [Message(role="user", content=prompt)]
        system = system_prompt or self.config.system_prompt

        response = await self._llm_client.complete(
            messages=messages,
            system=system,
            max_tokens=max_tokens,
        )
        return response.content

    async def _call_llm_json(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        max_tokens: int = 1024,
    ) -> Dict[str, Any]:
        """Call the LLM and parse JSON from the response."""
        raw = await self._call_llm(prompt, system_prompt, max_tokens)

        # Try to extract JSON from markdown code blocks
        if "```json" in raw:
            json_str = raw.split("```json")[1].split("```")[0].strip()
        elif "```" in raw:
            json_str = raw.split("```")[1].strip()
        else:
            json_str = raw

        return json.loads(json_str)

    def _get_fallback_finding(self, error: str) -> AuditFinding:
        """Generate a conservative fallback finding when LLM is unavailable."""
        if self.config.fallback_strategy == FallbackStrategy.CONSERVATIVE:
            return AuditFinding(
                agent_name=f"{self.config.agent_name}_Fallback",
                risk_score=75.0,
                confidence=0.2,
                summary=f"Automated fallback assessment. LLM unavailable: {error}",
                flags=["llm_unavailable", "fallback_assessment"],
                raw_reasoning=error,
            )
        else:  # NEUTRAL
            return AuditFinding(
                agent_name=f"{self.config.agent_name}_Fallback",
                risk_score=50.0,
                confidence=0.1,
                summary=f"Neutral fallback assessment. LLM unavailable: {error}",
                flags=["llm_unavailable", "neutral_fallback"],
                raw_reasoning=error,
            )


async def run_cross_examination(
    primary_agent: BaseSpecialistAgent,
    challenger_agent: BaseSpecialistAgent,
    context: Dict[str, Any],
) -> CrossExaminationResult:
    """
    Orchestrate adversarial cross-examination between two agents.

    1. Primary agent produces initial findings
    2. Challenger agent reviews primary's findings and produces counter-analysis
    3. Consensus risk is computed as weighted average
    4. Unresolved conflicts are surfaced

    Args:
        primary_agent: The first agent to produce findings
        challenger_agent: The agent that cross-examines the primary's output
        context: Shared context for both agents

    Returns:
        CrossExaminationResult with both findings and consensus
    """
    logger.info(
        f"Cross-examination: {primary_agent.config.agent_name} vs {challenger_agent.config.agent_name}"
    )

    # Step 1: Primary audit
    primary_finding = await primary_agent.execute_brief(context)

    # Step 2: Challenger gets primary's findings for cross-examination
    challenger_context = {
        **context,
        "primary_audit": {
            "agent_name": primary_finding.agent_name,
            "risk_score": primary_finding.risk_score,
            "summary": primary_finding.summary,
            "flags": primary_finding.flags,
        },
    }
    challenger_finding = await challenger_agent.execute_brief(challenger_context)

    # Step 3: Compute consensus risk (weighted average)
    primary_weight = primary_agent.config.risk_weight
    challenger_weight = challenger_agent.config.risk_weight
    total_weight = primary_weight + challenger_weight

    consensus_risk = (
        primary_finding.risk_score * primary_weight
        + challenger_finding.risk_score * challenger_weight
    ) / total_weight

    # Step 4: Identify unresolved conflicts
    conflicts: List[str] = []
    score_delta = abs(primary_finding.risk_score - challenger_finding.risk_score)
    if score_delta > 20:
        conflicts.append(
            f"Risk score divergence: {primary_finding.risk_score:.0f} vs {challenger_finding.risk_score:.0f} (delta: {score_delta:.0f})"
        )

    primary_flags = set(primary_finding.flags)
    challenger_flags = set(challenger_finding.flags)
    unique_to_primary = primary_flags - challenger_flags
    unique_to_challenger = challenger_flags - primary_flags
    if unique_to_primary:
        conflicts.append(f"Flags only in primary: {', '.join(unique_to_primary)}")
    if unique_to_challenger:
        conflicts.append(f"Flags only in challenger: {', '.join(unique_to_challenger)}")

    return CrossExaminationResult(
        primary=primary_finding,
        challenger=challenger_finding,
        consensus_risk=round(consensus_risk, 2),
        unresolved_conflicts=conflicts,
    )
