"""
OpenAI LLMClient adapter.

Wraps the openai SDK and implements the LLMClient protocol.

Usage:
    from agentic_core.adapters import OpenAIAdapter
    llm = OpenAIAdapter(api_key=os.environ['OPENAI_API_KEY'])
"""

from __future__ import annotations

from typing import Any, List, Optional

try:
    import openai
except ImportError:
    raise ImportError(
        "openai is not installed. Install it with: pip install agentic-core[openai]"
    )

from agentic_core.primitives import LLMClient, LLMResponse, Message


class OpenAIAdapter(LLMClient):
    def __init__(
        self,
        api_key: str,
        model: str = "gpt-4o",
        timeout: Optional[float] = None,
    ) -> None:
        self.model = model
        self._client = openai.OpenAI(api_key=api_key, timeout=timeout)

    async def complete(
        self,
        messages: List[Message],
        system: Optional[str] = None,
        max_tokens: int = 1024,
    ) -> LLMResponse:
        openai_messages = []
        if system:
            openai_messages.append({"role": "system", "content": system})

        for msg in messages:
            if msg.role == "system":
                continue
            openai_messages.append({"role": msg.role, "content": msg.content})

        response = self._client.chat.completions.create(
            model=self.model,
            messages=openai_messages,
            max_tokens=max_tokens,
        )

        choice = response.choices[0]
        return LLMResponse(content=choice.message.content or "", model=self.model)

    def is_healthy(self) -> bool:
        try:
            self._client.chat.completions.create(
                model=self.model,
                max_tokens=1,
                messages=[{"role": "user", "content": "ping"}],
            )
            return True
        except Exception:
            return False
