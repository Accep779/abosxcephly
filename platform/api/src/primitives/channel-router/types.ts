/**
 * @module @platform/shared-ts/channel-router
 * Types for the ChannelRouter.
 */

/** Normalised context produced by a channel adapter. */
export interface NormalizedContext {
  tenantId: string;
  userId: string;
  sessionId: string;
  channel: string;
  content: string;
  /** True for asynchronous webhook/background events. */
  isHeartbeat: boolean;
  metadata: Record<string, unknown>;
}

/** Incoming raw message from any channel. */
export interface ChannelMessage {
  channel: string;
  userId: string;
  tenantId: string;
  content: string;
  metadata?: Record<string, unknown>;
}

/**
 * Channel adapter interface — implement one per channel type.
 * The adapter normalises raw channel input and optionally post-processes output.
 */
export interface ChannelAdapter {
  /** Unique channel identifier (e.g. 'slack', 'discord', 'telegram'). */
  readonly channelName: string;
  /** Normalise raw message content for the channel. */
  normalize(content: string): string;
  /** Optional: build full context from a raw message. */
  buildContext?(message: ChannelMessage): Partial<NormalizedContext>;
  /** Optional: maximum response length for this channel. */
  maxResponseLength?: number;
}
