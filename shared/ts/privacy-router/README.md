# PrivacyRouter

Routes LLM requests to the appropriate provider based on tenant privacy policy and PII detection, with round-trip masking/unmasking of sensitive data.

## Constructor

```typescript
import { PrivacyRouter, PrivacyConfig, LLMProvider } from '@platform/shared-ts/privacy-router';

const providers = new Map<string, LLMProvider>([
  ['anthropic', myAnthropicProvider],
  ['ollama', myOllamaProvider],
]);

const config: PrivacyConfig = {
  piiPatterns: [],               // uses defaults (email, phone, card)
  primaryProvider: 'anthropic',
  fallbackProvider: 'ollama',
  routeLocalIfPii: true,
  privacyLevel: 'standard',
};

const router = new PrivacyRouter(config, providers);
```

## Usage Example

```typescript
// Mask PII before sending to cloud
const { maskedText, redactionMap, piiDetected } = router.mask(userMessage);

// Route to the correct provider
const provider = await router.route(userMessage);

// Call LLM with masked text
const response = await provider.complete({ messages: [{ role: 'user', content: maskedText }] });

// Unmask the response
const finalResponse = router.unmask(response.content, redactionMap);
```
