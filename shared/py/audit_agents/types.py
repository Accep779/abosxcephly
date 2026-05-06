"""
Types for the generic Audit Agents system.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional, Protocol, runtime_checkable


class FallbackStrategy(str, Enum):
    """Strategy when LLM is unavailable."""
    CONSERVATIVE = "conservative"
    NEUTRAL = "neutral"
    RAISE_ERROR = "raise_error"


@dataclass
class Message:
    """A message in an LLM conversation."""
    role: str  # 'system', 'user', 'assistant'
    content: str


@dataclass
class LLMResponse:
    """Response from an LLM completion call."""
    content: str
    model: str = ""
    usage: Dict[str, int] = field(default_factory=dict)


@runtime_checkable
class LLMClient(Protocol):
    """Injection interface for LLM providers."""
    async def complete(
        self,
        messages: List[Message],
        system: Optional[str] = None,
        max_tokens: int = 1024,
    ) -> LLMResponse: ...


@dataclass
class AuditConfig:
    """Configuration for a specialist audit agent."""
    agent_name: str
    system_prompt: str
    max_iterations: int = 5
    risk_weight: float = 1.0
    fallback_strategy: FallbackStrategy = FallbackStrategy.CONSERVATIVE
    temperature: float = 0.0
    model: Optional[str] = None


@dataclass
class AuditFinding:
    """Structured output from an audit agent."""
    agent_name: str
    risk_score: float
    confidence: float
    summary: str
    flags: List[str] = field(default_factory=list)
    raw_reasoning: str = ""


@dataclass
class CrossExaminationResult:
    """Result of adversarial cross-examination between two agents."""
    primary: AuditFinding
    challenger: AuditFinding
    consensus_risk: float
    unresolved_conflicts: List[str] = field(default_factory=list)
