"""
Base skill class for the skill registry.

Skills are self-contained capabilities that define what they can do (tools),
what data they need (state), and how they integrate with the system.
All voice-call-specific coupling has been removed.
"""

from __future__ import annotations

import abc
import asyncio
import inspect
import json
import logging
from typing import Any, Dict, List, Optional

from .skill_registry_types import (
    SkillConfig,
    SkillExecutionContext,
    SkillResult,
    Tool,
    WebhookConfig,
)

logger = logging.getLogger(__name__)


class BaseSkill(abc.ABC):
    """
    Abstract base class for all skills.

    Skills are self-contained capabilities that can be loaded/unloaded
    dynamically. Each skill defines what it can do (tools), what data
    it needs (state), and how it integrates with the system.

    Example:
        class GreetingSkill(BaseSkill):
            def __init__(self):
                super().__init__("greeting", "1.0.0")

            def get_tools(self) -> List[Tool]:
                return [Tool(name="greet", description="Greet the user", handler=self.handle_greet)]

            def get_prompt(self) -> Optional[str]:
                return "You can greet users by name."

            def handle_greet(self, name: str, ctx: SkillExecutionContext) -> str:
                return f"Hello {name}!"
    """

    def __init__(
        self,
        name: str,
        version: str,
        config: Optional[SkillConfig] = None,
        webhook: Optional[WebhookConfig] = None,
    ):
        self.name = name
        self.version = version
        self.config = config
        self.webhook = webhook
        self._tools: Dict[str, Tool] = {}
        self._is_loaded = False
        self._execution_counts: Dict[str, int] = {}
        self._max_tool_iterations = 10
        self._register_tools()

    @property
    def is_loaded(self) -> bool:
        return self._is_loaded

    @abc.abstractmethod
    def get_tools(self) -> List[Tool]:
        """Return list of tools this skill provides."""
        ...

    @abc.abstractmethod
    def get_prompt(self) -> Optional[str]:
        """Return system prompt addition for this skill."""
        ...

    def on_load(self) -> None:
        """Called when skill is loaded."""
        self._is_loaded = True

    def on_unload(self) -> None:
        """Called when skill is unloaded."""
        self._is_loaded = False

    def on_session_start(self, ctx: SkillExecutionContext) -> None:
        """Called at the start of each session/execution."""
        pass

    def on_session_end(self, ctx: SkillExecutionContext) -> None:
        """Called at the end of each session/execution."""
        self._execution_counts = {}

    async def execute_tool(
        self, tool_name: str, params: Dict[str, Any], ctx: SkillExecutionContext
    ) -> Any:
        """Execute a tool by name with guardrails."""
        if tool_name not in self._tools:
            raise ValueError(f"Tool '{tool_name}' not found in skill '{self.name}'")

        tool = self._tools[tool_name]

        # Guard against infinite loops
        count = self._execution_counts.get(tool_name, 0)
        if count >= self._max_tool_iterations:
            raise RuntimeError(
                f"Tool execution limit reached for '{tool_name}' (limit: {self._max_tool_iterations})"
            )
        self._execution_counts[tool_name] = count + 1

        if not tool.handler:
            raise ValueError(f"Tool '{tool_name}' has no handler")

        # Inject context if handler accepts it
        sig = inspect.signature(tool.handler)
        if "ctx" in sig.parameters:
            params["ctx"] = ctx

        try:
            result = tool.handler(**params)
            if inspect.iscoroutine(result) or asyncio.iscoroutine(result):
                return await result
            return result
        except Exception as e:
            logger.error(f"Error executing tool '{tool_name}': {e}")
            return json.dumps(
                {"error": "ToolExecutionError", "message": str(e), "tool": tool_name}
            )

    def validate_state(self, ctx: SkillExecutionContext) -> tuple[bool, List[str]]:
        """Validate that required state is present in the context."""
        if not self.config:
            return True, []
        missing = [k for k in self.config.required_state if ctx.get(k) is None]
        return len(missing) == 0, missing

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "version": self.version,
            "description": self.config.description if self.config else "",
            "is_loaded": self.is_loaded,
            "tools": [
                {"name": t.name, "description": t.description}
                for t in self._tools.values()
            ],
        }

    def _register_tools(self) -> None:
        for tool in self.get_tools():
            self._tools[tool.name] = tool
