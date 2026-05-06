"""
Audit agents — bundled primitives for PyPI distribution.
"""

from .types import (
    AuditConfig,
    AuditFinding,
    CrossExaminationResult,
    FallbackStrategy,
    LLMClient,
    LLMResponse,
    Message,
)
from .base_agent import (
    BaseSpecialistAgent,
    run_cross_examination,
)

__all__ = [
    "AuditConfig",
    "AuditFinding",
    "CrossExaminationResult",
    "FallbackStrategy",
    "LLMClient",
    "LLMResponse",
    "Message",
    "BaseSpecialistAgent",
    "run_cross_examination",
]
