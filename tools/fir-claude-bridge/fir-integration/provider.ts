// The contract every AI provider adapter implements. Adapters only translate one structured-output request into
// their SDK's call and back; caching, rate limiting, settings and schema validation live in AiService, so adding a
// provider means one adapter file plus its entry in catalog.ts.

import type { z } from "zod";

export type Effort = "low" | "medium" | "high" | "xhigh" | "max";

export interface GenerateRequest {
  model: string; // the provider's model id
  system: string;
  prompt: string;
  schema: z.ZodType; // the output shape (adapters with native schema support pass it on; AiService validates every result)
  jsonSchema: Record<string, unknown>; // the same shape as JSON Schema, for adapters that need it
  thinking: boolean; // false only where the model allows it (catalog.ts ThinkingCaps)
  effort: Effort; // one the model supports (already clamped); each adapter maps it to its own reasoning control
  maxTokens: number;
}

export interface GenerateResult {
  output: unknown; // parsed JSON, validated by AiService against the schema
  servedModel: string; // the model that answered, as reported by the provider
  inputTokens: number;
  outputTokens: number;
}

export interface AiProvider {
  readonly id: string;
  readonly configured: boolean; // its API key is present in the environment
  generate(req: GenerateRequest): Promise<GenerateResult>;
}

// Provider-neutral failures; AiService turns them into HTTP responses.
export class AiRefusalError extends Error {} // the model declined (safety)
export class AiIncompleteError extends Error {} // cut off or not valid output
export class AiRateLimitError extends Error {} // the provider is busy / over quota
export class AiAuthError extends Error {} // the API key was rejected
export class AiProviderError extends Error {} // anything else from the provider

// Shared helpers for adapters
export function parseJson(text: string | null | undefined): unknown {
  if (!text?.trim()) throw new AiIncompleteError("The model returned no output");
  const body = text.trim().replace(/^```(?:json)?\s*/i, "").replace(/\s*```$/, "");
  try {
    return JSON.parse(body);
  } catch {
    throw new AiIncompleteError("The model's output was not valid JSON");
  }
}
