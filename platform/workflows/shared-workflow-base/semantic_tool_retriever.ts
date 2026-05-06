/**
 * SemanticToolRetriever — retrieves the most relevant tools for a given user message
 * using embeddings stored in Redis.
 *
 * When tool count exceeds ~50, passing all schemas to the LLM bloats the prompt.
 * This module provides semantic retrieval to return only the top-K relevant tools.
 */

import { Redis } from 'ioredis';

export interface Tool {
  name: string;
  description: string;
  riskLevel: RiskLevel;
  inputSchema?: unknown;
  execute?: (input: unknown, context?: unknown) => Promise<unknown>;
}

export enum RiskLevel {
  LOW = 'LOW',
  MEDIUM = 'MEDIUM',
  HIGH = 'HIGH',
  CRITICAL = 'CRITICAL',
}

interface ToolEmbedding {
  name: string;
  description: string;
  riskLevel: RiskLevel;
  embedding: number[];
  inputSchema?: unknown;
}

interface RetrievalConfig {
  redis: Redis;
  keyPrefix?: string;
  embeddingDim?: number;
  topK?: number;
}

export class SemanticToolRetriever {
  private readonly redis: Redis;
  private readonly prefix: string;
  private readonly embeddingDim: number;
  private readonly topK: number;

  constructor(config: RetrievalConfig) {
    this.redis = config.redis;
    this.prefix = config.keyPrefix ?? 'agentic:semantic:';
    this.embeddingDim = config.embeddingDim ?? 1536;
    this.topK = config.topK ?? 10;
  }

  /**
   * Register a tool and generate/store its embedding.
   * Call this when tools are registered in ToolRegistry.
   */
  async registerTool(tool: Tool): Promise<void> {
    const embedding = await this._generateEmbedding(tool.description);

    const toolData: ToolEmbedding = {
      name: tool.name,
      description: tool.description,
      riskLevel: tool.riskLevel ?? RiskLevel.MEDIUM,
      embedding,
      inputSchema: tool.inputSchema,
    };

    await this.redis.hset(
      `${this.prefix}tools`,
      tool.name,
      JSON.stringify(toolData)
    );

    await this.redis.set(
      `${this.prefix}embedding:${tool.name}`,
      Buffer.from(new Float32Array(embedding).buffer)
    );
  }

  /**
   * Unregister a tool and remove its embedding.
   */
  async unregisterTool(name: string): Promise<void> {
    await this.redis.hdel(`${this.prefix}tools`, name);
    await this.redis.del(`${this.prefix}embedding:${name}`);
  }

  /**
   * Retrieve the top-K semantically relevant tools for a user message.
   * Falls back to all tools if vector search is unavailable.
   */
  async getRelevantTools(
    userMessage: string,
    topK?: number
  ): Promise<Tool[]> {
    const k = topK ?? this.topK;

    try {
      const queryEmbedding = await this._generateEmbedding(userMessage);

      const toolNames = await this.redis.hkeys(`${this.prefix}tools`);

      if (toolNames.length === 0) {
        return [];
      }

      const similarities: Array<{ name: string; score: number; tool: ToolEmbedding }> = [];

      for (const name of toolNames) {
        const embKey = `${this.prefix}embedding:${name}`;
        const embBuf = await this.redis.getBuffer(embKey);

        if (!embBuf) continue;

        const embedding = new Float32Array(embBuf.buffer, embBuf.byteOffset, this.embeddingDim);
        const similarity = this._cosineSimilarity(queryEmbedding, Array.from(embedding));

        const toolJson = await this.redis.hget(`${this.prefix}tools`, name);
        if (toolJson) {
          similarities.push({
            name,
            score: similarity,
            tool: JSON.parse(toolJson),
          });
        }
      }

      similarities.sort((a, b) => b.score - a.score);

      return similarities.slice(0, k).map((s) => ({
        name: s.tool.name,
        description: s.tool.description,
        riskLevel: s.tool.riskLevel,
        inputSchema: s.tool.inputSchema,
      }));
    } catch (err) {
      console.warn('[SemanticToolRetriever] Vector search unavailable, falling back:', err);
      return this._getAllTools();
    }
  }

  /**
   * Generate an embedding for a text string.
   * Uses a simple TF-IDF style embedding as fallback when no embedding service is configured.
   * In production, replace with OpenAI embeddings or similar.
   */
  private async _generateEmbedding(text: string): Promise<number[]> {
    const words = text.toLowerCase().split(/\W+/).filter(Boolean);
    const embedding = new Array<number>(this.embeddingDim).fill(0);

    for (let i = 0; i < words.length; i++) {
      const word = words[i];
      let hash = 0;
      for (let j = 0; j < word.length; j++) {
        hash = (hash * 31 + word.charCodeAt(j)) >>> 0;
      }

      const idx = hash % this.embeddingDim;
      embedding[idx] += 1 / (i + 1);
    }

    const magnitude = Math.sqrt(embedding.reduce((sum, val) => sum + val * val, 0));
    if (magnitude > 0) {
      for (let i = 0; i < embedding.length; i++) {
        embedding[i] /= magnitude;
      }
    }

    return embedding;
  }

  private _cosineSimilarity(a: number[], b: number[]): number {
    if (a.length !== b.length) return 0;

    let dotProduct = 0;
    let normA = 0;
    let normB = 0;

    for (let i = 0; i < a.length; i++) {
      dotProduct += a[i] * b[i];
      normA += a[i] * a[i];
      normB += b[i] * b[i];
    }

    const denominator = Math.sqrt(normA) * Math.sqrt(normB);
    return denominator === 0 ? 0 : dotProduct / denominator;
  }

  private async _getAllTools(): Promise<Tool[]> {
    const toolJsonMap = await this.redis.hgetall(`${this.prefix}tools`);
    return Object.values(toolJsonMap).map((json) => {
      const tool: ToolEmbedding = JSON.parse(json);
      return {
        name: tool.name,
        description: tool.description,
        riskLevel: tool.riskLevel,
        inputSchema: tool.inputSchema,
      };
    });
  }

  /**
   * Check if the vector store is available.
   */
  async isAvailable(): Promise<boolean> {
    try {
      await this.redis.ping();
      return true;
    } catch {
      return false;
    }
  }
}
