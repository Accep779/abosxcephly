"""
Built-in adapters for LLM providers and telemetry storage.

Usage:
    from agentic_core.adapters import AnthropicAdapter, OpenAIAdapter, RedisTelemetryStore

    llm = AnthropicAdapter(api_key=os.environ['ANTHROPIC_API_KEY'])
    store = RedisTelemetryStore(redis_url="redis://localhost:6379")
"""

from agentic_core.adapters.anthropic import AnthropicAdapter
from agentic_core.adapters.openai import OpenAIAdapter
from agentic_core.adapters.redis_telemetry import RedisTelemetryStore

__all__ = ["AnthropicAdapter", "OpenAIAdapter", "RedisTelemetryStore"]
