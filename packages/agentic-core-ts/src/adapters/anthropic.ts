/**
 * Anthropic LLMProvider adapter.
 *
 * Wraps @anthropic-ai/sdk and maps to the LLMProvider interface
 * expected by AgentBrain.
 *
 * Usage:
 *   import { AnthropicAdapter } from '@agentic-core/engine/adapters';
 *   const provider = new AnthropicAdapter({ apiKey: process.env.ANTHROPIC_API_KEY });
 */

import type { CompletionOptions, CompletionResponse } from '../primitives/agent-brain/types.js';

interface AnthropicConfig {
  apiKey: string;
  model?: string;
  timeout?: number;
}

export class AnthropicAdapter {
  private readonly client: any;
  readonly model: string;

  constructor(config: AnthropicConfig) {
    this.model = config.model ?? 'claude-3-5-sonnet-20241022';

    let AnthropicSDK: any;
    try {
      AnthropicSDK = require('@anthropic-ai/sdk');
    } catch {
      throw new Error(
        '@anthropic-ai/sdk is not installed. Install it with: npm install @anthropic-ai/sdk'
      );
    }

    this.client = new AnthropicSDK({ apiKey: config.apiKey, timeout: config.timeout });
  }

  async complete(options: CompletionOptions): Promise<CompletionResponse> {
    const messages: Array<{ role: 'user' | 'assistant'; content: string }> = [];

    for (const msg of options.messages) {
      if (msg.role === 'system') continue;
      messages.push({ role: msg.role as 'user' | 'assistant', content: msg.content });
    }

    const params: Record<string, any> = {
      model: options.model ?? this.model,
      max_tokens: options.context?.max_tokens ?? 1024,
      messages,
    };

    if (options.tools && options.tools.length > 0) {
      params.tools = options.tools.map((t) => ({
        name: t.name,
        description: t.description,
        input_schema: t.input_schema,
      }));
    }

    if (options.temperature !== undefined) {
      params.temperature = options.temperature;
    }

    const response = await this.client.messages.create(params);

    const content = response.content[0];
    if (content.type === 'tool_use') {
      return {
        content: '',
        toolCalls: response.content
          .filter((block: any) => block.type === 'tool_use')
          .map((block: any) => ({
            id: block.id,
            name: block.name,
            input: block.input,
          })),
      };
    }

    return { content: content.text ?? '' };
  }

  async isHealthy(): Promise<boolean> {
    try {
      await this.client.messages.create({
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
