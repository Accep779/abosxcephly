"""
agentic-core: Durable workflow execution, serialised agent context,
and sovereign policy gating — open framework.

Quickstart:
    from agentic_core import BaseSpecialistAgent, AuditConfig
    from agentic_core.adapters import AnthropicAdapter

    agent = BaseSpecialistAgent(
        config=AuditConfig(agent_name='analyst', system_prompt='You are a financial analyst...'),
        llm_client=AnthropicAdapter(api_key=os.environ['ANTHROPIC_API_KEY'])
    )

    finding = await agent.execute_brief(context={'entity_id': '123', 'payload': {...}})
"""

from agentic_core.primitives.audit_agents import (
    AuditConfig,
    AuditFinding,
    CrossExaminationResult,
    FallbackStrategy,
    LLMClient,
    LLMResponse,
    Message,
    BaseSpecialistAgent,
    run_cross_examination,
)
from agentic_core.primitives.autonomy_threshold import (
    ThresholdService,
    TelemetryStore,
    ThresholdConfig,
    ThresholdExplanation,
    ThresholdSource,
)
from agentic_core.primitives.skill_registry import (
    BaseSkill,
    WebhookConfig,
    SkillEngine,
    SkillResult,
)
from agentic_core.primitives.temporal_workflow import (
    BaseWorkflow,
    ActivityRegistry,
    HumanApprovalSignal,
    RetryPolicy,
    WorkflowConfig,
    WorkflowEntity,
    WorkflowResult,
    WorkflowSignal,
    WorkflowStatus,
)

__version__ = "0.1.0"

__all__ = [
    "__version__",
    # Audit agents
    "AuditConfig",
    "AuditFinding",
    "CrossExaminationResult",
    "FallbackStrategy",
    "LLMClient",
    "LLMResponse",
    "Message",
    "BaseSpecialistAgent",
    "run_cross_examination",
    # Autonomy threshold
    "ThresholdService",
    "TelemetryStore",
    "ThresholdConfig",
    "ThresholdExplanation",
    "ThresholdSource",
    # Skill registry
    "BaseSkill",
    "WebhookConfig",
    "SkillEngine",
    "SkillResult",
    # Temporal workflow
    "ActivityRegistry",
    "BaseWorkflow",
    "HumanApprovalSignal",
    "RetryPolicy",
    "WorkflowConfig",
    "WorkflowEntity",
    "WorkflowResult",
    "WorkflowSignal",
    "WorkflowStatus",
]
