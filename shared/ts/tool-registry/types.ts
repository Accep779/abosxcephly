/**
 * @module @platform/shared-ts/tool-registry
 * Types for the generic ToolRegistry.
 */

import { RiskLevel } from '../policy-engine/types';

/** Execution context passed to every tool — callers define its shape. */
export interface ExecutionContext {
  tenantId: string;
  userId?: string;
  sessionId?: string;
  [key: string]: unknown;
}

/** Generic tool definition. */
export interface Tool<TInput = unknown, TOutput = unknown> {
  name: string;
  description: string;
  /** JSON Schema or Zod schema describing the input shape. */
  inputSchema: unknown;
  riskLevel: RiskLevel;
  /** Execute the tool. The registry wraps this so it never throws. */
  execute: (input: TInput, ctx: ExecutionContext) => Promise<TOutput>;
}

/** Result of executing a tool — errors are surfaced in the shape, never thrown. */
export interface ToolExecutionResult<T = unknown> {
  success: boolean;
  output?: T;
  error?: string;
  /** Wall-clock duration of the tool execution in milliseconds. */
  durationMs: number;
}

/** Constructor configuration for the ToolRegistry. */
export interface ToolRegistryConfig {
  /** If true, validate input against inputSchema before execution. @default true */
  validateInput?: boolean;
}
