# policy-gated-agent

Demonstrates wiring `PolicyEngine` into `AgentBrain` so that high-risk tool calls pause for human approval instead of executing automatically.

**What it shows:**
- `PolicyEngine` with a `PolicyLoader` that returns tenant-specific policies
- Tool risk levels (`LOW`, `HIGH`) influencing policy decisions
- `pauseOnGate: true` causing the brain to return `status: 'paused'` with a `gateReason`
- How to resume execution after human approval (call `brain.run()` again)

**To run:**
```bash
npm install
REDIS_URL=redis://localhost:6379 ANTHROPIC_API_KEY=sk-... npx tsx index.ts
```

**Key takeaway:** The `PolicyEngine` intercepts every tool call before it executes. For low-risk tools it returns `action: 'execute'`. For high-risk tools (or tools configured with `behavior: 'always'` in the gate config) it returns `action: 'gate'`, which causes `AgentBrain` to pause and return `status: 'paused'`. This is the foundation of human-in-the-loop compliance workflows.
