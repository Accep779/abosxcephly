/**
 * @module @platform/shared-ts/channel-router
 *
 * Routes messages from any channel through a normalisation layer.
 * Adapters are registered at runtime via ChannelRegistry, enabling
 * new channels to be added without modifying the router.
 */

import type { ChannelAdapter, ChannelMessage, NormalizedContext } from './types';

export type { ChannelAdapter, ChannelMessage, NormalizedContext } from './types';

/* ── Built-in adapters ──────────────────────────────────────────────── */

const trimNormalize = (content: string) => content.trim();

/** Heartbeat adapter for async webhook / background events. */
export class HeartbeatAdapter implements ChannelAdapter {
  readonly channelName = 'heartbeat';
  normalize(content: string): string { return content.trim(); }
  buildContext(message: ChannelMessage): Partial<NormalizedContext> {
    return { isHeartbeat: true };
  }
}

/** Slack adapter — strips @mentions, channel refs, and special tokens. */
export class SlackAdapter implements ChannelAdapter {
  readonly channelName = 'slack';
  readonly maxResponseLength = 4000;
  private patterns = [/<@[A-Z0-9]+>/g, /<#[A-Z0-9]+\|[^>]+>/g, /<![A-Z0-9]+>/g];
  normalize(content: string): string {
    let c = content;
    for (const p of this.patterns) c = c.replace(p, '');
    return c.trim();
  }
}

/** Discord adapter — strips user/channel/role mentions. */
export class DiscordAdapter implements ChannelAdapter {
  readonly channelName = 'discord';
  readonly maxResponseLength = 2000;
  normalize(content: string): string {
    return content.replace(/<@!?\d+>/g, '').replace(/<#\d+>/g, '').replace(/<@&\d+>/g, '').trim();
  }
}

/** Telegram adapter. */
export class TelegramAdapter implements ChannelAdapter {
  readonly channelName = 'telegram';
  readonly maxResponseLength = 4096;
  normalize = trimNormalize;
}

/** Email adapter — strips quoted replies and signatures. */
export class EmailAdapter implements ChannelAdapter {
  readonly channelName = 'email';
  normalize(content: string): string {
    let c = content.split('\n---\n')[0];
    const m = c.match(/^(.+?)(?:\nOn .+ wrote:)/s);
    if (m) c = m[1];
    return c.split('\n').filter((l) => !l.startsWith('> ')).join('\n').trim();
  }
}

/* ── ChannelRegistry ────────────────────────────────────────────────── */

export class ChannelRegistry {
  private adapters = new Map<string, ChannelAdapter>();

  /** Register a channel adapter. */
  register(adapter: ChannelAdapter): void {
    this.adapters.set(adapter.channelName, adapter);
  }

  /** Get an adapter by channel name. */
  get(channelName: string): ChannelAdapter | undefined {
    return this.adapters.get(channelName);
  }

  /** List all registered channel names. */
  list(): string[] {
    return Array.from(this.adapters.keys());
  }

  /** Create a registry pre-loaded with all built-in adapters. */
  static withDefaults(): ChannelRegistry {
    const registry = new ChannelRegistry();
    registry.register(new HeartbeatAdapter());
    registry.register(new SlackAdapter());
    registry.register(new DiscordAdapter());
    registry.register(new TelegramAdapter());
    registry.register(new EmailAdapter());
    // Generic adapters for common channels
    for (const name of ['webchat', 'web', 'api']) {
      registry.register({ channelName: name, normalize: trimNormalize });
    }
    return registry;
  }
}

/* ── ChannelRouter ──────────────────────────────────────────────────── */

export class ChannelRouter {
  constructor(private registry: ChannelRegistry) {}

  /**
   * Normalise an incoming message and produce a NormalizedContext.
   * The router does NOT invoke the brain — that is the caller's concern.
   */
  route(message: ChannelMessage): NormalizedContext {
    const adapter = this.registry.get(message.channel);
    const normalize = adapter?.normalize ?? trimNormalize;

    const normalizedContent = normalize(message.content);

    const sessionId =
      (message.metadata?.sessionId as string) ??
      `${message.tenantId}-${Date.now()}`;

    const base: NormalizedContext = {
      tenantId: message.tenantId,
      userId: message.userId,
      sessionId,
      channel: message.channel,
      content: normalizedContent,
      isHeartbeat: message.channel === 'heartbeat',
      metadata: message.metadata ?? {},
    };

    // Let the adapter contribute extra context fields
    if (adapter?.buildContext) {
      Object.assign(base, adapter.buildContext(message));
    }

    return base;
  }

  /**
   * Truncate a response to the channel's max length if needed.
   */
  postprocess(response: string, channel: string): string {
    const adapter = this.registry.get(channel);
    const maxLen = adapter?.maxResponseLength;
    if (maxLen && response.length > maxLen) {
      return response.substring(0, maxLen - 3) + '...';
    }
    return response;
  }
}
