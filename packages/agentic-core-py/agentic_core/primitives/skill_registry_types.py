"""
Types for the generic Skill Registry.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class WebhookConfig:
    """Configuration for skills that need to signal a downstream system."""
    url: str
    headers: Dict[str, str] = field(default_factory=dict)
    retry_attempts: int = 3
    timeout_seconds: int = 10


@dataclass
class SkillExecutionContext:
    """Generic execution context replacing voice-call-specific SkillState."""
    session_id: str
    tenant_id: str
    metadata: Dict[str, Any] = field(default_factory=dict)

    def get(self, key: str, default: Any = None) -> Any:
        return self.metadata.get(key, default)

    def set(self, key: str, value: Any) -> None:
        self.metadata[key] = value


@dataclass
class SkillResult:
    """Result of a skill execution."""
    outcome: str
    signals: List[Dict[str, Any]] = field(default_factory=list)
    score: Optional[float] = None
    webhook_delivered: bool = False


@dataclass
class SkillConfig:
    """Configuration loaded from YAML frontmatter or code."""
    name: str
    version: str
    description: str
    author: Optional[str] = None
    dependencies: List[str] = field(default_factory=list)
    required_state: List[str] = field(default_factory=list)
    produces_state: List[str] = field(default_factory=list)
    triggers: List[str] = field(default_factory=list)
    permissions: List[str] = field(default_factory=list)
    tools: List[str] = field(default_factory=list)
    category: Optional[str] = None
    config: Dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_yaml(cls, data: Dict[str, Any]) -> SkillConfig:
        tools_raw = data.get("tools", [])
        if isinstance(tools_raw, str):
            tools = [t.strip() for t in tools_raw.split(",") if t.strip()]
        else:
            tools = [str(t).strip() for t in tools_raw]

        return cls(
            name=data.get("name", "unnamed"),
            version=data.get("version", "0.1.0"),
            description=data.get("description", ""),
            author=data.get("author"),
            dependencies=data.get("dependencies", []),
            required_state=data.get("requires_state", []),
            produces_state=data.get("produces_state", []),
            triggers=data.get("triggers", []),
            permissions=data.get("permissions", []),
            tools=tools,
            category=data.get("category"),
            config=data.get("config", {}),
        )


@dataclass
class ToolParameter:
    """Parameter definition for a skill tool."""
    name: str
    type: str  # string, number, boolean, object, array
    description: str
    required: bool = True
    default: Any = None
    enum: Optional[List[Any]] = None


@dataclass
class Tool:
    """A tool exposed by a skill."""
    name: str
    description: str
    parameters: List[ToolParameter] = field(default_factory=list)
    handler: Any = None  # Callable
    return_type: str = "string"

    def to_openai_schema(self) -> Dict[str, Any]:
        properties = {}
        required = []
        for param in self.parameters:
            prop: Dict[str, Any] = {"type": param.type, "description": param.description}
            if param.enum:
                prop["enum"] = param.enum
            properties[param.name] = prop
            if param.required:
                required.append(param.name)

        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": {
                    "type": "object",
                    "properties": properties,
                    "required": required,
                },
            },
        }
