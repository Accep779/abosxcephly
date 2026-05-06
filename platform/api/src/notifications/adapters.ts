export interface ChannelAdapter {
    id: string;
    send(tenantId: string, event: NotificationEvent, config: any): Promise<boolean>;
}

export interface NotificationEvent {
    type: 'workflow_status' | 'human_checkpoint' | 'escalation' | 'alert';
    workflowId: string;
    message: string;
    metadata?: Record<string, any>;
    urgency: 'low' | 'medium' | 'high' | 'critical';
}

export class EmailAdapter implements ChannelAdapter {
    id = 'email';

    async send(tenantId: string, event: NotificationEvent, config: any): Promise<boolean> {
        const { toOptions, smtpString } = config;
        if (!toOptions || !smtpString) return false;

        // In a real implementation this sends an email via SMTP standard library
        console.log(`[EmailAdapter] Sent email to ${toOptions.join(', ')} about workflow: ${event.message}`);
        return true;
    }
}

export class WebhookAdapter implements ChannelAdapter {
    id = 'webhook';

    async send(tenantId: string, event: NotificationEvent, config: any): Promise<boolean> {
        const { url, secret } = config;
        if (!url) return false;

        // Uses native fetch or axios to POST event payload
        console.log(`[WebhookAdapter] Dispatched payload to ${url}`);
        try {
            // const res = await fetch(url, { ... })
            return true;
        } catch {
            return false;
        }
    }
}

export class DashboardAdapter implements ChannelAdapter {
    id = 'dashboard';
    
    constructor(private readonly sseEmitter: any) {}

    async send(tenantId: string, event: NotificationEvent, config: any): Promise<boolean> {
        // Triggers UI SSE (Server Sent Events) 
        console.log(`[DashboardAdapter] Pushing SSE update to tenant ${tenantId} dashboard`);
        if (this.sseEmitter) {
            this.sseEmitter.emit(tenantId, {
                channel: 'dashboard',
                payload: event
            });
        }
        return true;
    }
}

export class ChannelRegistry {
    private adapters: Map<string, ChannelAdapter> = new Map();

    register(adapter: ChannelAdapter) {
        this.adapters.set(adapter.id, adapter);
    }

    getAdapter(id: string): ChannelAdapter | undefined {
        return this.adapters.get(id);
    }
}
