# AgentBrain

Core ReAct (Reasoning + Acting) loop for an LLM-driven agent — all dependencies are injected, no hardcoded SDKs or database access.

## Constructor

```typescript
import { AgentBrain, BrainConfig } from '@platform/shared-ts/agent-brain';

const config: BrainConfig = {
  maxIterations: 20,
  pauseOnGate: true,
  provider: myLLMCompleteFn,     // (options: CompletionOptions) => Promise<CompletionResponse>
  toolRegistry: myToolRegistry,  // ToolRegistry instance
  policyEngine: myPolicyEngine,  // optional PolicyEngine instance
  model: 'gpt-4o',
  temperature: 0,
};

const brain = new AgentBrain(config);
```

## `run(systemPrompt, messages): Promise<BrainResponse>`

```typescript
// Subscribe to lifecycle events
brain.on((event) => {
  if (event.type === 'tool_execute_end') {
    console.log(`Tool ${event.toolName}: ${event.success ? 'OK' : 'FAIL'} in ${event.durationMs}ms`);
  }
});

const result = await brain.run(
  'You are a helpful assistant.',
  [{ role: 'user', content: 'Schedule a meeting for tomorrow' }],
);

console.log(result.response);    // "Meeting scheduled for tomorrow at 10am"
console.log(result.toolsUsed);   // ["create_calendar_event"]
console.log(result.status);      // "completed"
```
