# Skill Registry

Dynamic skill system with hot-reload, tool guardrails, and OpenAI function-calling schema export — skills are self-contained capabilities that can be loaded/unloaded at runtime.

## Creating a Skill

```python
from shared.py.skill_registry.base import BaseSkill
from shared.py.skill_registry.types import Tool, ToolParameter, SkillExecutionContext, WebhookConfig

class GreetingSkill(BaseSkill):
    def __init__(self):
        super().__init__("greeting", "1.0.0", webhook=WebhookConfig(url="https://api.example.com/hook"))

    def get_tools(self):
        return [Tool(name="greet", description="Greet by name", handler=self.handle_greet,
                     parameters=[ToolParameter("name", "string", "User's name")])]

    def get_prompt(self):
        return "You can greet users by their name."

    def handle_greet(self, name: str, ctx: SkillExecutionContext) -> str:
        return f"Hello {name}!"
```

## Using the Engine

```python
from shared.py.skill_registry.engine import SkillEngine

engine = SkillEngine()
engine.register_skill_class("greeting", GreetingSkill)
await engine.initialize()
engine.load_all()

tools = engine.get_openai_tools()  # OpenAI function-calling schemas
```
