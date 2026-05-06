/**
 * simple-agent — minimal AgentBrain with two tools, no policy engine, no serialisation.
 *
 * Run: npx tsx index.ts
 * Requires: ANTHROPIC_API_KEY environment variable
 */

import { AgentBrain, ToolRegistry } from '@agentic-core/engine';
import { AnthropicAdapter } from '@agentic-core/engine/adapters';

// ── Tool definitions ────────────────────────────────────────────────────────

const tools = new ToolRegistry();

// Tool 1: Web search (low risk)
tools.register({
  name: 'search',
  riskLevel: 'LOW',
  description: 'Search the web for information about a query',
  inputSchema: {
    type: 'object',
    properties: {
      query: { type: 'string', description: 'The search query' },
    },
    required: ['query'],
  },
  execute: async ({ query }) => {
    // In production: call your search API
    return { results: [`Result for: ${query}`, 'Another relevant result'] };
  },
});

// Tool 2: Calculator (low risk)
tools.register({
  name: 'calculate',
  riskLevel: 'LOW',
  description: 'Perform a mathematical calculation',
  inputSchema: {
    type: 'object',
    properties: {
      expression: { type: 'string', description: 'Mathematical expression to evaluate' },
    },
    required: ['expression'],
  },
  execute: async ({ expression }) => {
    // Safe eval for demo purposes — in production use a safe math evaluator
    const result = Function(`"use strict"; return (${expression})`)();
    return { result };
  },
});

// ── Agent setup ─────────────────────────────────────────────────────────────

const brain = new AgentBrain({
  provider: new AnthropicAdapter({ apiKey: process.env.ANTHROPIC_API_KEY! }),
  toolRegistry: tools,
  maxIterations: 10,
  model: 'claude-sonnet-4-20250514',
});

// ── Run ─────────────────────────────────────────────────────────────────────

async function main() {
  console.log('🧠 Agent starting...\n');

  const result = await brain.run(
    'You are a helpful research assistant with access to search and calculator tools.',
    [
      {
        role: 'user',
        content:
          'Search for recent news about AI agents, then calculate how many days have passed since 2024-01-01.',
      },
    ]
  );

  console.log('─'.repeat(60));
  console.log(`Status: ${result.status}`);
  console.log(`Tools used: ${result.toolsUsed.join(', ') || 'none'}`);
  console.log(`\nResponse:\n${result.response}`);
}

main().catch(console.error);
