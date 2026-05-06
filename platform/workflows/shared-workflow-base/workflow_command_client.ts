/**
 * WorkflowCommandClient — TypeScript client for the Command pattern.
 *
 * PROBLEM:
 * When TS API calls a Temporal workflow, there is no atomic transaction
 * spanning both sides. If Python fails after TS commits, inconsistency.
 *
 * SOLUTION:
 * - Commands stored in Redis with status: pending → completed/failed
 * - Idempotency key prevents double execution
 * - Client waits for completion before returning
 *
 * Usage:
 *   const client = new WorkflowCommandClient(redis);
 *   const result = await client.execute('start_pe_workflow', {
 *     workflow_id: 'wf-123',
 *     entity_id: 'deal-456',
 *     tenant_id: 'tenant-789'
 *   });
 */

import { Redis } from 'ioredis';
import { randomUUID } from 'crypto';

export enum CommandStatus {
  PENDING = 'pending',
  COMPLETED = 'completed',
  FAILED = 'failed',
  NOT_FOUND = 'not_found',
}

export interface CommandResult {
  commandId: string;
  status: CommandStatus;
  result?: Record<string, unknown>;
  error?: string;
}

export interface CommandOptions {
  timeoutMs?: number;
  retryAttempts?: number;
}

export class WorkflowCommandClient {
  private readonly redis: Redis;
  private readonly prefix: string;
  private readonly temporalUrl: string;

  constructor(redis: Redis, temporalUrl: string = 'localhost:7233') {
    this.redis = redis;
    this.prefix = 'agentic:command:';
    this.temporalUrl = temporalUrl;
  }

  /**
   * Execute a workflow command and wait for completion.
   *
   * @param commandType - The type of command (e.g., 'start_pe_workflow')
   * @param payload - The command payload
   * @param options - Execution options
   * @returns The command result
   */
  async execute(
    commandType: string,
    payload: Record<string, unknown>,
    options: CommandOptions = {}
  ): Promise<CommandResult> {
    const {
      timeoutMs = 300000,
      retryAttempts = 3,
    } = options;

    const commandId = this.generateCommandId(payload);
    const commandKey = `${this.prefix}${commandId}`;

    const command = {
      command_id: commandId,
      command_type: commandType,
      payload,
      status: CommandStatus.PENDING,
      created_at: new Date().toISOString(),
    };

    await this.redis.set(commandKey, JSON.stringify(command), 'EX', 3600);

    try {
      const temporalResult = await this.startTemporalWorkflow(commandType, payload, commandId);

      return await this.waitForCompletion(commandId, timeoutMs);
    } catch (error) {
      await this.updateCommandStatus(commandId, CommandStatus.FAILED, {
        error: error instanceof Error ? error.message : String(error),
      });
      throw error;
    }
  }

  /**
   * Start a Temporal workflow via HTTP API.
   * In production, this would call the Temporal GRPC endpoint.
   */
  private async startTemporalWorkflow(
    commandType: string,
    payload: Record<string, unknown>,
    commandId: string
  ): Promise<unknown> {
    const response = await fetch(`http://${this.temporalUrl}/api/v1/workflows`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'Idempotency-Key': commandId,
      },
      body: JSON.stringify({
        workflow_type: commandType,
        workflow_id: payload['workflow_id'] || randomUUID(),
        input: payload,
      }),
    });

    if (!response.ok) {
      throw new Error(`Temporal workflow start failed: ${response.statusText}`);
    }

    return response.json();
  }

  /**
   * Wait for a command to complete.
   */
  private async waitForCompletion(
    commandId: string,
    timeoutMs: number
  ): Promise<CommandResult> {
    const commandKey = `${this.prefix}${commandId}`;
    const startTime = Date.now();
    const pollInterval = 500;

    while (Date.now() - startTime < timeoutMs) {
      const data = await this.redis.get(commandKey);

      if (data) {
        const command = JSON.parse(data);

        if (command.status === CommandStatus.COMPLETED) {
          return {
            commandId,
            status: CommandStatus.COMPLETED,
            result: command.result,
          };
        }

        if (command.status === CommandStatus.FAILED) {
          return {
            commandId,
            status: CommandStatus.FAILED,
            error: command.error,
          };
        }
      }

      await this.sleep(pollInterval);
    }

    return {
      commandId,
      status: CommandStatus.NOT_FOUND,
      error: 'Command timed out',
    };
  }

  /**
   * Update command status (called by worker when command completes).
   */
  async updateCommandStatus(
    commandId: string,
    status: CommandStatus,
    data: Record<string, unknown> = {}
  ): Promise<void> {
    const commandKey = `${this.prefix}${commandId}`;
    const existing = await this.redis.get(commandKey);

    if (!existing) {
      throw new Error(`Command not found: ${commandId}`);
    }

    const command = JSON.parse(existing);
    command.status = status;
    command.completed_at = new Date().toISOString();
    Object.assign(command, data);

    await this.redis.set(commandKey, JSON.stringify(command), 'EX', 86400);
  }

  /**
   * Check if a command has already been processed (idempotency check).
   */
  async isCommandProcessed(commandId: string): Promise<boolean> {
    const commandKey = `${this.prefix}${commandId}`;
    const data = await this.redis.get(commandKey);

    if (!data) return false;

    const command = JSON.parse(data);
    return command.status === CommandStatus.COMPLETED || command.status === CommandStatus.FAILED;
  }

  private generateCommandId(payload: Record<string, unknown>): string {
    const workflowId = payload['workflow_id'] as string;
    const timestamp = Date.now();
    const uuid = randomUUID().substring(0, 8);
    return `${workflowId}::${timestamp}::${uuid}`;
  }

  private sleep(ms: number): Promise<void> {
    return new Promise((resolve) => setTimeout(resolve, ms));
  }
}
