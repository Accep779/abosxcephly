/**
 * policy-gated-agent — AgentBrain with PolicyEngine wired in.
 *
 * Demonstrates how a 'gate' decision pauses the loop and returns
 * with status='paused' for human approval before resuming.
 *
 * Run: npx tsx index.ts
 * Requires: ANTHROPIC_API_KEY and a running Redis instance
 */

import { Redis } from 'ioredis';
import { AgentBrain, ToolRegistry, PolicyEngine, RiskLevel } from '@agentic-core/engine';
import { AnthropicAdapter } from '@agentic-core/engine/adapters';
import type { PolicyLoader, PolicyRecord, GateConfig, PolicyDecision } from '@agentic-core/engine';

// ── Mock PolicyLoader — replace with your storage backend ────────────────────

const mockPolicyLoader: PolicyLoader = {
  async loadPolicy(tenantId: string, toolName: string): Promise<PolicyRecord | null> {
    // Demo: tenant 'demo' has a policy that allows 'search' but gates 'send_email'
    if (tenantId === 'demo') {
      return {
        allowedTools: ['search', 'calculate'],
        blockedTools: [],
        privacyLevel: 'standard',
        localOnlyFields: [],
      };
    }
    return null;
  },

  async loadGateConfig(gateId: string): Promise<GateConfig | null> {
    // Gate config: 'send_email' always requires approval
    if (gateId.endsWith(':send_email')) {
      return {
        gateId: gateId,
        behavior: 'always',
        reason: 'Email tool requires human approval per policy.',
      };
    }
    return null;
  },
};

// ── Tool definitions ────────────────────────────────────────────────────────

const tools = new ToolRegistry();

tools.register({
  name: 'search',
  riskLevel: 'LOW',
  description: 'Search the web',
  inputSchema: { type: 'object', properties: { query: { type: 'string' } }, required: ['query'] },
  execute: async ({ query }) => ({ results: [`Result for: ${query}`] }),
});

tools.register({
  name: 'calculate',
  riskLevel: 'LOW',
  description: 'Perform calculations',
  inputSchema: { type: 'object', properties: { expression: { type: 'string' } }, required: ['expression'] },
  execute: async ({ expression }) => ({ result: Function(`"use strict"; return (${expression})`)() }),
});

// HIGH risk tool — PolicyEngine will gate this by default
tools.register({
  name: 'send_email',
  riskLevel: 'HIGH',
  description: 'Send an email to a recipient',
  inputSchema: {
    type: 'object',
    properties: {
      to: { type: 'string' },
      subject: { type: 'string' },
      body: { type: 'string' },
    },
    required: ['to', 'subject', 'body'],
  },
  execute: async ({ to, subject, body }) => ({
    sent: true,
    to,
    subject,
    preview: body.substring(0, 50),
  }),
});

// ── Policy engine setup ──────────────────────────────────────────────────────

const redis = new Redis(process.env.REDIS_URL ?? 'redis://localhost:6379');

const policyEngine = new PolicyEngine({
  loader: mockPolicyLoader,
  redis,
  cacheTtlSeconds: 60,
});

// ── Agent setup ─────────────────────────────────────────────────────────────

const brain = new AgentBrain({
  provider: new AnthropicAdapter({ apiKey: process.env.ANTHROPIC_API_KEY! }),
  toolRegistry: tools,
  policyEngine,
  maxIterations: 10,
  pauseOnGate: true, // <— key: pause instead of deny
});

// ── Run ─────────────────────────────────────────────────────────────────────

async function main() {
  console.log('🧠 Policy-gated agent starting...\n');

  // Scenario 1: Tool that should execute directly (LOW risk, not gated)
  console.log('── Test 1: LOW risk tool (should execute) ──');
  const result1 = await brain.run(
    'You are a helpful assistant with access to search.',
    [{ role: 'user', content: 'Search for AI news' }]
  );
  console.log(`Status: ${result1.status}`);
  console.log(`Tools used: ${result1.toolsUsed.join(', ') || 'none'}`);
  console.log(`Response: ${result1.response}\n`);

  // Scenario 2: HIGH risk tool — PolicyEngine gates it
  console.log('── Test 2: HIGH risk tool (should be gated) ──');
  const result2 = await brain.run(
    'You are a helpful assistant with access to email.',
    [
      {
        role: 'user',
        content: 'Send an email to boss@company.com saying "Hello from the agent"',
      },
    ]
  );
  console.log(`Status: ${result2.status}`);
  console.log(`Gate reason: ${result2.gateReason ?? 'N/A'}`);

  if (result2.status === 'paused') {
    console.log('\n✅ Policy gate working — execution paused, awaiting human approval.');
    console.log('In production: show this to a human, then call brain.run() again with the same context.');
  }

  await redis.quit();
}

main().catch(console.error);
