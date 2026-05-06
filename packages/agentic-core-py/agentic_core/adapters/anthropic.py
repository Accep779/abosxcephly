"""
Anthropic LLMClient adapter.

Wraps the anthropic SDK and implements the LLMClient protocol.

Usage:
    from agentic_core.adapters import AnthropicAdapter
    llm = AnthropicAdapter(api_key=os.environ['ANTHROPIC_API_KEY'])
"""

from __future__ import annotations

from typing import Any, List, Optional

try:
    import anthropic
except ImportError:
    raise ImportError(
        "anthropic is not installed. Install it with: pip install agentic-core[anthropic]"
    )

from agentic_core.primitives import LLMClient, LLMResponse, Message


class AnthropicAdapter(LLMClient):
    def __init__(
        self,
        api_key: str,
        model: str = "claude-sonnet-4-20250514",
        timeout: Optional[float] = None,
    ) -> None:
        self.model = model
        self._client = anthropic.Anthropic(api_key=api_key, timeout=timeout)

    async def complete(
        self,
        messages: List[Message],
        system: Optional[str] = None,
        max_tokens: int = 1024,
    ) -> LLMResponse:
        anthropic_messages = []
        for msg in messages:
            if msg.role == "system":
                continue
            anthropic_messages.append({"role": msg.role, "content": msg.content})

        params: dict[str, Any] = {
            "model": self.model,
            "max_tokens": max_tokens,
            "messages": anthropic_messages,
        }

        if system:
            params["system"] = system

        response = self._client.messages.create(**params)

        content = response.content[0]
        if hasattr(content, "text"):
            return LLMResponse(content=content.text, model=self.model)

        return LLMResponse(content=str(content), model=self.model)

    def is_healthy(self) -> bool:
        try:
            self._client.messages.create(
                model=self.model,
                max_tokens=1,
                messages=[{"role": "user", "content": "ping"}],
            )
            return True
        except Exception:
            return False
