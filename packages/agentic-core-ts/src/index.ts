/**
 * @agentic-core/engine
 *
 * Public API surface — re-exports all public types and classes.
 * A developer should be able to build a working agent in under 20 lines.
 *
 * Quickstart:
 *   import { AgentBrain, ToolRegistry } from '@agentic-core/engine';
 *   import { AnthropicAdapter } from '@agentic-core/engine/adapters';
 *
 *   const tools = new ToolRegistry();
 *   tools.register({ name: 'search', riskLevel: 'LOW', ... });
 *
 *   const brain = new AgentBrain({
 *     provider: new AnthropicAdapter({ apiKey: process.env.ANTHROPIC_API_KEY! }),
 *     toolRegistry: tools,
 *     maxIterations: 10,
 *   });
 *
 *   const result = await brain.run('You are a helpful assistant', [{ role: 'user', content: 'Hello' }]);
 */

export { AgentBrain, HEARTBEAT_OK, SILENT_REPLY_TOKEN } from './primitives/agent-brain/index.js';
export type {
  BrainConfig,
  BrainResponse,
  BrainEvent,
  BrainEventListener,
  CompletionOptions,
  CompletionResponse,
} from './primitives/agent-brain/types.js';

export { ToolRegistry, RiskLevel } from './primitives/tool-registry/index.js';
export type { Tool, ExecutionContext, ToolExecutionResult, ToolRegistryConfig } from './primitives/tool-registry/types.js';

export { PolicyEngine } from './primitives/policy-engine/index.js';
export { RiskLevel } from './primitives/policy-engine/types.js';
export type {
  PolicyLoader,
  PolicyRecord,
  GateConfig,
  PolicyDecision,
  PolicyEngineConfig,
} from './primitives/policy-engine/interfaces.js';
export type { RiskLevel as PolicyRiskLevel } from './primitives/policy-engine/types.js';

export { SessionLaneQueue } from './primitives/session-lane/index.js';
export type { LaneConfig, LaneMetrics } from './primitives/session-lane/types.js';

export { ChannelRouter, ChannelRegistry } from './primitives/channel-router/index.js';
export type {
  ChannelAdapter,
  HeartbeatAdapter,
  AgentContext,
  ChannelRouterConfig,
} from './primitives/channel-router/types.js';

export { PrivacyRouter } from './primitives/privacy-router/index.js';
export type {
  LLMProvider,
  PrivacyConfig,
  MaskedPayload,
  PrivacyRouterMetrics,
} from './primitives/privacy-router/types.js';
