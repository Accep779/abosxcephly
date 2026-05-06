/**
 * multichannel-agent — ChannelRouter normalising Telegram, webhook, and webchat
 * into a unified AgentContext.
 *
 * Demonstrates the omnichannel pattern: the same agent logic handles any channel
 * without channel-specific branching in your prompts.
 *
 * Run: npx tsx index.ts
 */

import {
  AgentBrain,
  ToolRegistry,
  ChannelRouter,
  type AgentContext,
} from '@agentic-core/engine';
import { AnthropicAdapter } from '@agentic-core/engine/adapters';

// ── Fake channel adapters (in production, these would be real integrations) ───

const telegramAdapter = {
  channelName: 'telegram',
  normalise: (rawPayload: any): AgentContext => ({
    channel: 'telegram',
    userId: String(rawPayload.message.from.id),
    sessionId: String(rawPayload.message.chat.id),
    message: rawPayload.message.text ?? '',
    metadata: { chatId: rawPayload.message.chat.id },
    isHeartbeat: false,
  }),
};

const webhookAdapter = {
  channelName: 'webhook',
  normalise: (rawPayload: any): AgentContext => ({
    channel: 'webhook',
    userId: rawPayload.sender?.userId ?? 'unknown',
    sessionId: rawPayload.eventId,
    message: rawPayload.text ?? rawPayload.query ?? '',
    metadata: { eventType: rawPayload.eventType },
    isHeartbeat: false,
  }),
};

const webchatAdapter = {
  channelName: 'webchat',
  normalise: (rawPayload: any): AgentContext => ({
    channel: 'webchat',
    userId: rawPayload.session?.userId ?? 'anonymous',
    sessionId: rawPayload.session?.sessionId ?? 'default',
    message: rawPayload.message,
    metadata: {},
    isHeartbeat: false,
  }),
};

// ── Channel router setup ─────────────────────────────────────────────────────

const router = new ChannelRouter({
  adapters: [telegramAdapter, webhookAdapter, webchatAdapter],
});

// ── Tool definitions ────────────────────────────────────────────────────────

const tools = new ToolRegistry();

tools.register({
  name: 'get_order_status',
  riskLevel: 'LOW',
  description: 'Get the status of an order',
  inputSchema: {
    type: 'object',
    properties: {
      orderId: { type: 'string', description: 'The order ID' },
    },
    required: ['orderId'],
  },
  execute: async ({ orderId }) => ({
    orderId,
    status: 'shipped',
    estimatedDelivery: '2026-04-05',
  }),
});

// ── Agent setup ─────────────────────────────────────────────────────────────

const brain = new AgentBrain({
  provider: new AnthropicAdapter({ apiKey: process.env.ANTHROPIC_API_KEY! }),
  toolRegistry: tools,
  maxIterations: 5,
});

// ── Simulate incoming requests from different channels ───────────────────────

async function simulateRequest(label: string, rawPayload: any) {
  console.log(`\n📱 ${label}`);
  console.log('Raw:', JSON.stringify(rawPayload).substring(0, 80) + '...');

  const ctx = router.route(rawPayload);
  console.log('Normalised:', {
    channel: ctx.channel,
    userId: ctx.userId,
    sessionId: ctx.sessionId,
    message: ctx.message.substring(0, 40) + (ctx.message.length > 40 ? '...' : ''),
  });

  const result = await brain.run(
    `You are a helpful customer service agent. The user is contacting you via ${ctx.channel}. Be concise and helpful.`,
    [{ role: 'user', content: ctx.message }],
    ctx // pass context through
  );

  console.log(`Response (${result.status}): ${result.response.substring(0, 80)}...`);
  return result;
}

async function main() {
  console.log('📡 Omnichannel agent — routing requests from multiple channels\n');

  // Simulate a Telegram message
  await simulateRequest('Telegram message', {
    message: { from: { id: 12345 }, chat: { id: 67890 }, text: 'What is my order status for order-123?' },
  });

  // Simulate a webhook event
  await simulateRequest('Webhook event', {
    eventType: 'order_inquiry',
    eventId: 'evt_abc123',
    sender: { userId: 'user_456' },
    text: 'Check order status for order-123',
  });

  // Simulate a webchat message
  await simulateRequest('Webchat message', {
    session: { userId: 'web_user_789', sessionId: 'sess_def' },
    message: 'Where is my order? order-123',
  });

  console.log('\n✅ All channels handled by the same agent logic — no channel-specific branching needed.');
}

main().catch(console.error);
