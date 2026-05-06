import { ChannelRegistry, NotificationEvent } from './adapters';

// In a real implementation this might be an actual AgentBrain or an LLM call parsing text
// We replicate the concept via the interface HeartbeatAdapter
export interface HeartbeatAdapter {
    shouldNotify(event: NotificationEvent): Promise<boolean>;
}

/**
 * The NotificationHub receives temporal/state change events,
 * routes them through the HeartbeatAdapter for relevance filtering,
 * and distributes them via the tenant's specified NotificationChannels if approved.
 */
export class NotificationHub {
    constructor(
        private readonly registry: ChannelRegistry,
        private readonly heartbeatAdapter: HeartbeatAdapter,
        private readonly getTenantConfig: (tenantId: string) => Promise<any>
    ) {}

    /**
     * Process an incoming workflow event.
     */
    async dispatchEvent(tenantId: string, event: NotificationEvent): Promise<void> {
        try {
            // 1. The "brain" decides if this event is worth notifying humans
            const worthwhile = await this.heartbeatAdapter.shouldNotify(event);
            if (!worthwhile && event.urgency !== 'critical') {
                console.log(`[NotificationHub] Event ${event.workflowId} suppressed by heartbeat adapter.`);
                return;
            }

            // 2. Lookup tenant notification channels
            const tenantConfig = await this.getTenantConfig(tenantId);
            if (!tenantConfig || !tenantConfig.notification_channels) {
                return;
            }

            // 3. Dispatch to all configured channels parallelly
            const dispatchPromises = tenantConfig.notification_channels.map(async (channelConfig: any) => {
                // Determine if this channel config covers this event type
                if (channelConfig.events && !channelConfig.events.includes(event.type) && !channelConfig.events.includes('*')) {
                    return;
                }

                const adapter = this.registry.getAdapter(channelConfig.id);
                if (adapter) {
                    await adapter.send(tenantId, event, channelConfig);
                } else {
                    console.warn(`[NotificationHub] Adapter ${channelConfig.id} not registered.`);
                }
            });

            await Promise.allSettled(dispatchPromises);
        } catch (error) {
            console.error(`[NotificationHub] Dispatch error:`, error);
        }
    }
}
