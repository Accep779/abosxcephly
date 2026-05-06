# agentic-core

**Durable workflow execution, serialised agent context, and sovereign policy gating — open framework.**

agentic-core is the only open framework combining durable workflow execution (via Temporal), adaptive autonomy thresholds, and adversarial audit agents in a single Python package. Unlike Temporal (pure workflow engine) or LangChain Python (primarily a prompting library), agentic-core gives you audit-specialist agents that cross-examine each other, adaptive approval thresholds that learn from human decisions, and workflow scaffolds that survive restarts.

Use this when you need:
- Specialist audit agents that catch each other's blind spots (adversarial cross-examination)
- Adaptive autonomy thresholds that learn from human approval patterns
- Durable Temporal workflows with configurable retry, timeouts, and human checkpoints
- Skill-based agent systems with webhook callbacks and filesystem hot-reload

Do **not** use this for simple single-turn chatbots, basic RAG pipelines, or anything that does not need durable execution or multi-agent audit workflows.

---

## Install

```bash
pip install agentic-core
```

For production use with specific providers:

```bash
pip install agentic-core[anthropic]   # Anthropic Claude
pip install agentic-core[openai]      # OpenAI GPT
pip install agentic-core[redis]       # Redis-backed telemetry
pip install agentic-core[temporal]    # Temporal workflow engine
pip install agentic-core[all]         # All dependencies
```

---

## Quickstart

```python
import asyncio
import os
from agentic_core import BaseSpecialistAgent, AuditConfig
from agentic_core.adapters import AnthropicAdapter

async def main():
    agent = BaseSpecialistAgent(
        config=AuditConfig(
            agent_name='analyst',
            system_prompt='You are a financial analyst. Assess risk based on provided data.',
        ),
        llm_client=AnthropicAdapter(api_key=os.environ['ANTHROPIC_API_KEY'])
    )

    finding = await agent.execute_brief(
        context={'entity_id': '123', 'payload': {'revenue': 1000000, 'debt': 500000}}
    )
    print(f"Risk score: {finding.risk_score}")
    print(f"Summary: {finding.summary}")

asyncio.run(main())
```

### Cross-examination example

```python
import asyncio
from agentic_core import (
    BaseSpecialistAgent, AuditConfig, run_cross_examination
)
from agentic_core.adapters import AnthropicAdapter

async def main():
    financial_agent = BaseSpecialistAgent(
        config=AuditConfig(
            agent_name='financial',
            system_prompt='You are a financial due diligence specialist.',
        ),
        llm_client=AnthropicAdapter(),
    )

    legal_agent = BaseSpecialistAgent(
        config=AuditConfig(
            agent_name='legal',
            system_prompt='You are a legal compliance specialist.',
        ),
        llm_client=AnthropicAdapter(),
    )

    result = await run_cross_examination(
        primary_agent=financial_agent,
        challenger_agent=legal_agent,
        context={'entity_id': 'deal-123', 'payload': {...}}
    )

    print(f"Consensus risk: {result.consensus_risk}")
    print(f"Conflicts: {result.unresolved_conflicts}")

asyncio.run(main())
```

---

## Core concepts

### BaseSpecialistAgent

Abstract base class for domain-specific audit agents. Subclasses implement `_run_reasoning_loop()` with their domain logic. The base handles LLM interaction, fallback strategies, and structured output parsing.

[Full documentation](docs/base-specialist-agent.md)

### run_cross_examination

Module-level function that orchestrates adversarial validation between two agents. Primary agent produces findings; challenger reviews and counters. Returns weighted consensus risk and surfaces unresolved conflicts.

[Full documentation](docs/cross-examination.md)

### ThresholdService

Adaptive autonomy threshold that determines when the system can approve decisions without human review. Starts conservative (cold-start value), learns from human decisions, and clamps to safe bounds.

[Full documentation](docs/threshold-service.md)

### SkillEngine

Hot-reloadable skill registry for voice/async agents. Skills have lifecycle hooks (`on_call_start`, `on_call_end`) and optional webhook callbacks for downstream signalling.

[Full documentation](docs/skill-engine.md)

### BaseWorkflow

Abstract Temporal workflow scaffold with signal handling, human approval checkpoints, and configurable retry policies. Subclasses implement `run()` with domain logic and use the `ActivityRegistry` to execute activities by name.

[Full documentation](docs/base-workflow.md)

---

## Adapters

Built-in adapters:

| Adapter | Install extra | Description |
|---------|---------------|-------------|
| `AnthropicAdapter` | `pip install agentic-core[anthropic]` | Anthropic Claude via official SDK |
| `OpenAIAdapter` | `pip install agentic-core[openai]` | OpenAI GPT via official SDK |
| `RedisTelemetryStore` | `pip install agentic-core[redis]` | Redis-backed decision storage for ThresholdService |

### Implementing a custom LLM client

Implement the `LLMClient` protocol:

```python
from typing import Protocol, runtime_checkable
from agentic_core.audit_agents.types import LLMClient, LLMResponse, Message

@runtime_checkable
class MyCustomAdapter(LLMClient):
    def __init__(self, api_key: str):
        self.api_key = api_key

    async def complete(
        self,
        messages: list[Message],
        system: str | None = None,
        max_tokens: int = 1024,
    ) -> LLMResponse:
        # Call your LLM provider
        response = await my_provider.complete(messages, system, max_tokens)
        return LLMResponse(content=response.text, model=self.model)
```

---

## When to use this

**Good fits:**
- Multi-agent audit systems requiring adversarial cross-validation
- Business processes with human approval checkpoints (due diligence, compliance reviews)
- Adaptive approval systems that learn from operator decisions
- Durable workflows with configurable retry, timeout, and human-in-the-loop
- Skill-based agent systems with webhook callbacks

**Poor fits:**
- Simple single-turn chatbots (use the LLM SDK directly)
- Basic RAG pipelines (use LangChain or similar)
- Any use case not requiring durable execution or multi-agent workflows

---

## Licence

Apache 2.0
