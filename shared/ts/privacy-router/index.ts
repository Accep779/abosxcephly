/**
 * @module @platform/shared-ts/privacy-router
 *
 * Routes LLM requests based on privacy policy and PII detection.
 * Masks sensitive data before sending to cloud providers and can
 * unmask responses using a redaction map.
 */

import type { LLMProvider, PrivacyConfig, MaskedPayload, PrivacyRouterMetrics } from './types';

export type { LLMProvider, PrivacyConfig, MaskedPayload, PrivacyRouterMetrics } from './types';

/** Default PII patterns: email, US phone, credit card. */
const DEFAULT_PII_PATTERNS: RegExp[] = [
  /[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}/g,
  /\b\d{3}[-.]?\d{3}[-.]?\d{4}\b/g,
  /\b\d{4}[- ]?\d{4}[- ]?\d{4}[- ]?\d{4}\b/g,
];

export class PrivacyRouter {
  private readonly config: PrivacyConfig;
  private readonly providers: Map<string, LLMProvider>;
  private metrics: PrivacyRouterMetrics = {
    piiDetections: 0,
    localRoutings: 0,
    fallbackActivations: 0,
  };

  /**
   * @param config  - Per-tenant privacy settings
   * @param providers - Map of provider name → LLMProvider implementation
   */
  constructor(config: PrivacyConfig, providers: Map<string, LLMProvider>) {
    this.config = {
      ...config,
      piiPatterns: config.piiPatterns.length > 0 ? config.piiPatterns : DEFAULT_PII_PATTERNS,
    };
    this.providers = providers;
  }

  /**
   * Select the appropriate LLM provider based on privacy policy and content.
   */
  async route(text: string): Promise<LLMProvider> {
    // local-only = never send to cloud
    if (this.config.privacyLevel === 'local-only') {
      this.metrics.localRoutings++;
      return this.getProvider('ollama');
    }

    // Route to local if PII detected and policy says so
    if (this.config.routeLocalIfPii && this.detectPII(text)) {
      this.metrics.localRoutings++;
      return this.getProvider('ollama');
    }

    // Try primary
    const primary = this.providers.get(this.config.primaryProvider);
    if (primary && (await primary.isHealthy())) {
      return primary;
    }

    // Fallback
    this.metrics.fallbackActivations++;
    if (this.config.fallbackProvider) {
      const fallback = this.providers.get(this.config.fallbackProvider);
      if (fallback && (await fallback.isHealthy())) return fallback;
    }

    // Last resort: local
    this.metrics.localRoutings++;
    return this.getProvider('ollama');
  }

  /**
   * Mask PII in text and return a MaskedPayload with a redaction map
   * that can be used to unmask the LLM response.
   */
  mask(text: string): MaskedPayload {
    if (!text) return { maskedText: text, redactionMap: new Map(), piiDetected: false };

    const redactionMap = new Map<string, string>();
    let masked = text;
    let counter = 0;

    for (const pattern of this.config.piiPatterns) {
      // Reset lastIndex for global regexes
      pattern.lastIndex = 0;
      masked = masked.replace(pattern, (match) => {
        const placeholder = `[REDACTED_${counter++}]`;
        redactionMap.set(placeholder, match);
        return placeholder;
      });
    }

    const piiDetected = redactionMap.size > 0;
    if (piiDetected) this.metrics.piiDetections++;

    return { maskedText: masked, redactionMap, piiDetected };
  }

  /**
   * Unmask a response using the redaction map from a previous `mask()` call.
   */
  unmask(text: string, redactionMap: Map<string, string>): string {
    let unmasked = text;
    for (const [placeholder, original] of redactionMap) {
      unmasked = unmasked.replaceAll(placeholder, original);
    }
    return unmasked;
  }

  /** Detect whether text contains PII. */
  detectPII(text: string): boolean {
    for (const pattern of this.config.piiPatterns) {
      pattern.lastIndex = 0;
      if (pattern.test(text)) return true;
    }
    return false;
  }

  /** Return a snapshot of routing metrics. */
  getMetrics(): PrivacyRouterMetrics {
    return { ...this.metrics };
  }

  /** Reset metrics counters to zero. */
  resetMetrics(): void {
    this.metrics = { piiDetections: 0, localRoutings: 0, fallbackActivations: 0 };
  }

  private getProvider(name: string): LLMProvider {
    const p = this.providers.get(name);
    if (!p) {
      const first = this.providers.values().next().value;
      if (!first) throw new Error('No LLM providers registered');
      return first;
    }
    return p;
  }
}
