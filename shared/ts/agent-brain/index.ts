/**
 * @module @platform/shared-ts/agent-brain
 *
 * Core ReAct (Reasoning + Acting) loop for an LLM-driven agent.
 * All dependencies are injected — no hardcoded LLM SDKs, no database,
 * no session management. The caller owns serialisation and persistence.
 *
 * Key improvement over the original: parallel tool execution via
 * Promise.allSettled() instead of sequential for-loop.
 */

import type {
  BrainConfig,
  BrainResponse,
  BrainEvent,
  BrainEventListener,
  CompletionOptions,
  CompletionResponse,
} from './types';

export type {
  BrainConfig,
  BrainResponse,
  BrainEvent,
  BrainEventListener,
  CompletionOptions,
  CompletionResponse,
} from './types';

/** Termination tokens — the LLM can include these to signal special exit conditions. */
export const HEARTBEAT_OK = 'HEARTBEAT_OK';
export const SILENT_REPLY_TOKEN = '__SILENT__';

export class AgentBrain {
  private readonly config: BrainConfig;
  private listeners: BrainEventListener[] = [];

  constructor(config: BrainConfig) {
    this.config = {
      maxIterations: config.maxIterations ?? 20,
      pauseOnGate: config.pauseOnGate ?? true,
      temperature: config.temperature ?? 0,
      ...config,
    };
  }

  /** Subscribe to brain lifecycle events for observability. */
  on(listener: BrainEventListener): () => void {
    this.listeners.push(listener);
    return () => {
      this.listeners = this.listeners.filter((l) => l !== listener);
    };
  }

  /**
   * Run the ReAct loop for a single user message.
   *
   * @param systemPrompt - The system prompt (built by the caller)
   * @param messages      - Conversation history + new user message
   * @returns BrainResponse with the final text and tool usage
   */
  async run(
    systemPrompt: string,
    messages: Array<{ role: string; content: string; tool_call_id?: string }>,
    context: any = {},
  ): Promise<BrainResponse> {
    const state = [
      { role: 'system', content: systemPrompt },
      ...messages,
    ];

    const toolsUsed: string[] = [];
    let iteration = 0;

    while (iteration < this.config.maxIterations) {
      iteration++;

      // ── LLM call ─────────────────────────────────────────────────
      this.emit({ type: 'llm_call_start', iteration });

      const completionOpts: CompletionOptions = {
        model: this.config.model ?? 'default',
        messages: state,
        tools: this.config.toolRegistry.getSchemas(),
        temperature: this.config.temperature,
        context,
      };

      const response: CompletionResponse = await this.config.provider(completionOpts);

      // Parse structured response
      let parsed: { thought?: string; toolCalls?: Array<{ id?: string; name: string; parameters?: Record<string, unknown>; input?: Record<string, unknown> }>; content?: string };
      try {
        const jsonMatch = response.content?.match(/```json\n([\s\S]*?)\n```/) || [null, response.content];
        parsed = JSON.parse(jsonMatch[1] || response.content || '{}');
      } catch {
        parsed = { content: response.content ?? '' };
      }

      // Use native toolCalls if provider returned them, otherwise use parsed
      const toolCalls = response.toolCalls ?? parsed.toolCalls ?? [];
      const hasToolCalls = toolCalls.length > 0;

      this.emit({ type: 'llm_call_end', iteration, hasToolCalls });

      state.push({ role: 'assistant', content: JSON.stringify(parsed) });

      // ── Tool execution (parallel) ────────────────────────────────
      if (hasToolCalls) {
        const toolPromises = toolCalls.map(async (toolCall) => {
          const toolName = toolCall.name;
          const toolInput = toolCall.parameters ?? toolCall.input ?? {};
          const callId = toolCall.id ?? `call_${Date.now()}_${Math.random().toString(36).substring(2, 7)}`;

          // Policy check
          if (this.config.policyEngine) {
            const riskLevel = this.config.toolRegistry.getRiskLevel(toolName);
            const decision = await this.config.policyEngine.evaluate('__ctx__', toolName, riskLevel);

            if (decision.action === 'deny') {
              return { callId, content: JSON.stringify({ success: false, error: `Denied: ${decision.reason}` }) };
            }

            if (decision.action === 'gate' && this.config.pauseOnGate) {
              return { callId, gated: true, reason: decision.reason };
            }
          }

          // Execute tool
          this.emit({ type: 'tool_execute_start', toolName, iteration });
          const start = Date.now();

          const result = await this.config.toolRegistry.execute(
            toolName,
            toolInput,
            context,
          );

          toolsUsed.push(toolName);
          this.emit({
            type: 'tool_execute_end',
            toolName,
            success: result.success,
            durationMs: Date.now() - start,
            iteration,
          });

          return { callId, content: JSON.stringify(result) };
        });

        const results = await Promise.allSettled(toolPromises);

        for (const settled of results) {
          if (settled.status === 'fulfilled') {
            const r = settled.value;

            // Handle gated tool — pause execution
            if (r.gated) {
              this.emit({ type: 'loop_complete', totalIterations: iteration, toolsUsed });
              return {
                response: `Approval required: ${r.reason}`,
                toolsUsed,
                messages: state.slice(1),
                status: 'paused',
                gateReason: r.reason,
              };
            }

            state.push({ role: 'tool', content: r.content!, tool_call_id: r.callId });
          } else {
            state.push({
              role: 'tool',
              content: JSON.stringify({ success: false, error: settled.reason?.message ?? 'Unknown error' }),
            });
          }
        }

        continue; // next iteration after tool results
      }

      // ── Termination check ────────────────────────────────────────
      const content = parsed.content ?? '';

      if (content.includes(HEARTBEAT_OK) || content.includes(SILENT_REPLY_TOKEN)) {
        this.emit({ type: 'loop_complete', totalIterations: iteration, toolsUsed });
        return { 
          response: content.includes(HEARTBEAT_OK) ? HEARTBEAT_OK : '', 
          toolsUsed, 
          messages: state.slice(1), // Exclude original system prompt
          status: 'completed' 
        };
      }

      // Normal completion — return the response
      this.emit({ type: 'loop_complete', totalIterations: iteration, toolsUsed });
      return {
        response: content || 'Done.',
        toolsUsed,
        messages: state.slice(1), // Exclude original system prompt
        status: 'completed',
      };
    }

    // Max iterations reached
    this.emit({ type: 'loop_complete', totalIterations: iteration, toolsUsed });
    return { 
      response: 'Max iterations reached.', 
      toolsUsed, 
      messages: state.slice(1),
      status: 'max_iterations' 
    };
  }

  private emit(event: BrainEvent): void {
    for (const listener of this.listeners) {
      try {
        listener(event);
      } catch {
        // swallow listener errors
      }
    }
  }
}
