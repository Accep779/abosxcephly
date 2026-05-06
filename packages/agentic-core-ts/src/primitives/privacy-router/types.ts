/**
 * @module @platform/shared-ts/privacy-router
 * Types for the PrivacyRouter.
 */

/** LLM provider interface — callers implement this per provider. */
export interface LLMProvider {
  complete(params: { messages: Array<{ role: string; content: string }>; model?: string }): Promise<{ content: string }>;
  isHealthy(): Promise<boolean>;
  readonly model: string;
}

/** Per-tenant privacy configuration. */
export interface PrivacyConfig {
  /** Regex patterns that detect PII. Default patterns match emails, phones, credit cards. */
  piiPatterns: RegExp[];
  /** Primary LLM provider to use. */
  primaryProvider: 'anthropic' | 'openai' | 'ollama' | string;
  /** Fallback provider when primary is unavailable. */
  fallbackProvider?: 'anthropic' | 'openai' | 'ollama' | string;
  /** If true, route to local provider when PII is detected. @default true */
  routeLocalIfPii: boolean;
  /** Privacy level — 'local-only' never sends to cloud. */
  privacyLevel: 'standard' | 'local-only';
}

/** A sanitized payload with a map to reverse the redactions after LLM response. */
export interface MaskedPayload {
  /** The sanitized text with PII replaced by placeholders. */
  maskedText: string;
  /** Map of placeholder → original value for unmasking. */
  redactionMap: Map<string, string>;
  /** Whether any PII was detected in the original text. */
  piiDetected: boolean;
}

/** Metrics tracking privacy routing decisions. */
export interface PrivacyRouterMetrics {
  /** Number of times PII was detected in input text. */
  piiDetections: number;
  /** Number of times traffic was routed to a local provider. */
  localRoutings: number;
  /** Number of times the fallback provider was used. */
  fallbackActivations: number;
}
