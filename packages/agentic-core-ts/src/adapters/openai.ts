/**
 * OpenAI LLMProvider adapter.
 *
 * Wraps the openai SDK and maps to the LLMProvider interface
 * expected by AgentBrain.
 *
 * Usage:
 *   import { OpenAIAdapter } from '@agentic-core/engine/adapters';
 *   const provider = new OpenAIAdapter({ apiKey: process.env.OPENAI_API_KEY });
 */

import type { CompletionOptions, CompletionResponse } from '../primitives/agent-brain/types.js';

interface OpenAIConfig {
  apiKey: string;
  model?: string;
  timeout?: number;
}

export class OpenAIAdapter {
  private readonly client: any;
  readonly model: string;

  constructor(config: OpenAIConfig) {
    this.model = config.model ?? 'gpt-4o';

    let OpenAI: any;
    try {
      OpenAI = require('openai');
    } catch {
      throw new Error('openai is not installed. Install it with: npm install openai');
    }

    this.client = new OpenAI({ apiKey: config.apiKey, timeout: config.timeout });
  }

  async complete(options: CompletionOptions): Promise<CompletionResponse> {
    const messages = options.messages.map((msg) => ({
      role: msg.role,
      content: msg.content,
    }));

    const params: Record<string, any> = {
      model: options.model ?? this.model,
      messages,
    };

    if (options.tools && options.tools.length > 0) {
      params.tools = options.tools.map((t) => ({
        type: 'function',
        function: {
          name: t.name,
          description: t.description,
          parameters: t.input_schema,
        },
      }));
    }

    if (options.temperature !== undefined) {
      params.temperature = options.temperature;
    }

    const response = await this.client.chat.completions.create(params);

    const choice = response.choices[0];
    if (choice.finish_reason === 'tool_calls' && choice.message.tool_calls) {
      return {
        content: '',
        toolCalls: choice.message.tool_calls.map((tc: any) => ({
          id: tc.id,
          name: tc.function.name,
          input: JSON.parse(tc.function.arguments),
        })),
      };
    }

    return { content: choice.message.content ?? '' };
  }

  async isHealthy(): Promise<boolean> {
    try {
      await this.client.chat.completions.create({
        model: this.model,
        max_tokens: 1,
        messages: [{ role: 'user', content: 'ping' }],
      });
      return true;
    } catch {
      return false;
    }
  }
}
