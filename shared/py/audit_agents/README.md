# Audit Agents

Generic base class for specialist audit agents with LLM-powered reasoning, configurable fallback strategies, and adversarial cross-examination between agents.

## Creating an Agent

```python
from shared.py.audit_agents.base_agent import BaseSpecialistAgent
from shared.py.audit_agents.types import AuditConfig, AuditFinding, FallbackStrategy

class SecurityAuditAgent(BaseSpecialistAgent):
    def __init__(self, llm_client):
        super().__init__(
            config=AuditConfig(
                agent_name="SecurityAuditor",
                system_prompt="You are a security audit specialist...",
                max_iterations=5,
                fallback_strategy=FallbackStrategy.CONSERVATIVE,
            ),
            llm_client=llm_client,
        )

    async def _run_reasoning_loop(self, context):
        result = await self._call_llm_json(f"Audit entity {context['entity_id']}")
        return AuditFinding(
            agent_name=self.config.agent_name,
            risk_score=result["risk_score"],
            confidence=0.85,
            summary=result["summary"],
            flags=result.get("flags", []),
        )
```

## Cross-Examination

```python
from shared.py.audit_agents.base_agent import run_cross_examination

result = await run_cross_examination(financial_agent, legal_agent, context)
print(result.consensus_risk)           # 42.5
print(result.unresolved_conflicts)     # ["Risk score divergence: 30 vs 55"]
```
