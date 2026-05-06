# simple-agent

Demonstrates the minimum viable setup for an `AgentBrain` with two tools and no additional complexity.

**What it shows:**
- Registering tools with `ToolRegistry`
- Wiring in an LLM provider via `AnthropicAdapter`
- Running a single user message through the ReAct loop
- Accessing the response and tool usage metadata

**To run:**
```bash
npm install
ANTHROPIC_API_KEY=sk-... npx tsx index.ts
```

**Key takeaway:** With just these ~60 lines, you have a working agent with tool calls, parallel execution, and structured output. No policy engine, no session serialisation, no channel routing — just the core loop.
