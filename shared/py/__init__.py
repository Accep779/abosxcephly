"""
Shared Python primitives — extracted, generalised, dependency-injected.
"""

from audit_agents.base_agent import BaseSpecialistAgent, run_cross_examination
from audit_agents.types import (
    AuditConfig,
    AuditFinding,
    CrossExaminationResult,
    FallbackStrategy,
    LLMClient,
    LLMResponse,
    Message,
)
from autonomy_threshold.threshold import ThresholdService
from autonomy_threshold.types import (
    TelemetryStore,
    ThresholdConfig,
    ThresholdExplanation,
    ThresholdSource,
)
from skill_registry.base import BaseSkill, WebhookConfig
from skill_registry.engine import SkillEngine, SkillResult
from temporal_workflow.workflow import BaseWorkflow
from temporal_workflow.types import (
    ActivityRegistry,
    HumanApprovalSignal,
    RetryPolicy,
    WorkflowConfig,
    WorkflowEntity,
    WorkflowResult,
    WorkflowSignal,
    WorkflowStatus,
)
