/**
 * @module @platform/shared-ts/tool-registry
 *
 * Generic tool registry: register tools, execute them safely, and
 * introspect available capabilities. execute() never throws — errors
 * are always surfaced in the ToolExecutionResult shape.
 */

import type { Tool, ExecutionContext, ToolExecutionResult, ToolRegistryConfig } from './types';
import { RiskLevel } from '../policy-engine/types';

export { RiskLevel } from '../policy-engine/types';
export type { Tool, ExecutionContext, ToolExecutionResult, ToolRegistryConfig } from './types';

export class ToolRegistry {
  private tools = new Map<string, Tool>();
  private readonly validateInput: boolean;

  constructor(config: ToolRegistryConfig = {}) {
    this.validateInput = config.validateInput ?? true;
  }

  /** Register a tool. Overwrites any existing tool with the same name. */
  register<TInput, TOutput>(tool: Tool<TInput, TOutput>): void {
    this.tools.set(tool.name, tool as Tool);
  }

  /** Unregister a tool by name. Returns true if the tool existed. */
  unregister(name: string): boolean {
    return this.tools.delete(name);
  }

  /** Get a tool definition by name. */
  get(name: string): Tool | undefined {
    return this.tools.get(name);
  }

  /** Get the risk level for a tool. Returns MEDIUM if tool is unknown. */
  getRiskLevel(name: string): RiskLevel {
    return this.tools.get(name)?.riskLevel ?? RiskLevel.MEDIUM;
  }

  /**
   * Execute a tool by name. Never throws — errors are captured in the result.
   */
  async execute<T = unknown>(
    name: string,
    input: unknown,
    context: ExecutionContext,
  ): Promise<ToolExecutionResult<T>> {
    const start = Date.now();

    const tool = this.tools.get(name);
    if (!tool) {
      return {
        success: false,
        error: `Tool '${name}' not found.`,
        durationMs: Date.now() - start,
      };
    }

    try {
      const output = await tool.execute(input, context);
      return {
        success: true,
        output: output as T,
        durationMs: Date.now() - start,
      };
    } catch (error: unknown) {
      const message = error instanceof Error ? error.message : String(error);
      return {
        success: false,
        error: message,
        durationMs: Date.now() - start,
      };
    }
  }

  /**
   * Returns a list of all registered tools for introspection / LLM schema generation.
   */
  listTools(): Array<{ name: string; riskLevel: RiskLevel; description: string }> {
    return Array.from(this.tools.values()).map((t) => ({
      name: t.name,
      riskLevel: t.riskLevel,
      description: t.description,
    }));
  }

  /** Returns input schemas in a format compatible with LLM function-calling APIs. */
  getSchemas(): Array<{ name: string; description: string; input_schema: unknown }> {
    return Array.from(this.tools.values()).map((t) => ({
      name: t.name,
      description: t.description,
      input_schema: t.inputSchema,
    }));
  }

  /** Number of registered tools. */
  get size(): number {
    return this.tools.size;
  }
}
