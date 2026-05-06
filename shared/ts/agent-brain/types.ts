/**
 * @module @platform/shared-ts/agent-brain
 * Types for the AgentBrain core ReAct loop.
 */

import type { LLMProvider } from '../privacy-router/types';
import type { PolicyEngine } from '../policy-engine/index';
import type { ToolRegistry } from '../tool-registry/index';

/** Options passed to the LLM provider for a completion request. */
export interface CompletionOptions {
  model: string;
  messages: Array<{ role: string; content: string; tool_call_id?: string }>;
  tools?: Array<{ name: string; description: string; input_schema: unknown }>;
  temperature?: number;
  /** Runtime context (e.g. tenantId, userId) for the provider. */
  context?: any;
}

/** Structured response from an LLM completion call. */
export interface CompletionResponse {
  content: string | null;
  toolCalls?: Array<{ id: string; name: string; input: Record<string, unknown> }>;
}

/** Configuration for the AgentBrain. */
export interface BrainConfig {
  /** Maximum ReAct loop iterations before force-stopping. @default 20 */
  maxIterations: number;
  /** If true, pause execution when a gate decision is returned. @default true */
  pauseOnGate: boolean;
  /** LLM completion function. */
  provider: (options: CompletionOptions) => Promise<CompletionResponse>;
  /** Optional policy engine for pre-execution checks. */
  policyEngine?: PolicyEngine;
  /** Tool registry containing available tools. */
  toolRegistry: ToolRegistry;
  /** LLM model identifier. */
  model?: string;
  /** Sampling temperature. @default 0 */
  temperature?: number;
}

/** Response from processing a message through the brain. */
export interface BrainResponse {
  /** The final text response from the agent. */
  response: string;
  /** Names of tools that were executed during this run. */
  toolsUsed: string[];
  /** The updated conversation history including tool calls and responses. */
  messages: Array<{ role: string; content: string; tool_call_id?: string }>;
  /** Status of the run. */
  status: 'completed' | 'paused' | 'max_iterations';
  /** If status is 'paused', the reason for pausing. */
  gateReason?: string;
}

/** Events emitted by the brain for observability. */
export type BrainEvent =
  | { type: 'tool_execute_start'; toolName: string; iteration: number }
  | { type: 'tool_execute_end'; toolName: string; success: boolean; durationMs: number; iteration: number }
  | { type: 'llm_call_start'; iteration: number }
  | { type: 'llm_call_end'; iteration: number; hasToolCalls: boolean }
  | { type: 'loop_complete'; totalIterations: number; toolsUsed: string[] };

/** Listener callback for brain events. */
export type BrainEventListener = (event: BrainEvent) => void;
