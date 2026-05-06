/**
 * @module @platform/shared-ts/policy-engine
 * Interfaces for the PolicyEngine dependency injection layer.
 */

/** A stored policy record for a tenant + tool combination. */
export interface PolicyRecord {
  allowedTools: string[];
  blockedTools: string[];
  privacyLevel: string;
  localOnlyFields: string[];
}

/** Gate configuration controlling when manual approval is required. */
export interface GateConfig {
  gateId: string;
  behavior: 'always' | 'risk_based' | 'never';
  reason: string;
}

/**
 * Injection interface — implement this to provide policy storage.
 * The PolicyEngine never touches a database directly; instead it
 * calls these methods to load tenant policies.
 */
export interface PolicyLoader {
  loadPolicy(tenantId: string, toolName: string): Promise<PolicyRecord | null>;
  loadGateConfig(gateId: string): Promise<GateConfig | null>;
}

/** The result of evaluating a tool call against a tenant's policy. */
export type PolicyDecision =
  | { action: 'execute'; reason: string; riskLevel: string }
  | { action: 'gate'; reason: string; gateId?: string; riskLevel: string }
  | { action: 'deny'; reason: string; riskLevel: string };
