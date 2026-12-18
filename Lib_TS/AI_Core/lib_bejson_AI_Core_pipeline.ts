/**
 * Library:         lib_bejson_AI_Core_pipeline.ts
 * Family:          AI_Core
 * Module Purpose:  Tier 1/2/3 Execution Gateway Parity — Preprocessor, Postprocessor, Translator,
 *                  SPI Interfaces, Multi-Engine Router, Dispatcher, Response Helpers, & Context Bubble Allocator.
 *                  Browser & Node portable with pluggable transport (zero client-side secret exposure).
 * Architecture:    BEJSON 105 Multi-AI Gateway (TypeScript Parity of Lib_PY/AI_Core)
 * Version:         2.2.0
 * Release_Version: 320
 * Date:            2026-12-16
 * Author:          Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
 * Format_Creator:  Elton Boehnen
 * RELATIONAL_ID:   c64b7861-4119-4499-989a-4f97251ce38c
 */

import {
  AIException,
  ERR_AI_DISPATCH_FAILED,
  ERR_AI_ENGINE_SWITCH_FAILED,
  ERR_AI_NO_HEALTHY_ENGINE,
  ERR_AI_OUTPUT_VALIDATION_FAILED,
  ERR_AI_POSTPROCESS_REJECTED,
  ERR_AI_PREPROCESS_REJECTED,
  ERR_AI_PROVIDER_NOT_REGISTERED,
  ERR_AI_SANITIZER_BLOCKED,
  ERR_AI_TOKEN_LIMIT_EXCEEDED,
  ERR_AI_TRANSLATION_FAILED,
  ERR_AI_UNKNOWN_PROVIDER,
  ERR_AI_XML_PARSE_FAILED,
} from "./lib_bejson_AI_Core_errors";
import {
  build_bejson_105_ai_response,
  estimate_tokens,
  extract_json_payload,
  extract_xml_blocks,
  normalize_inbound_payload,
  redact_provider_error_text,
  strip_xml_blocks,
} from "./lib_bejson_AI_Core_features_common";
import { DEFAULT_TEXT_MODEL_ID, Resolve_Model_Identifier } from "./lib_bejson_AI_Core_models";
import type { BEJSON105Document } from "./lib_bejson_AI_Core_core_bridge";

export const VERSION = "2.2.0";

// ---------------------------------------------------------------------------
// SPI Interfaces & Lifecycle
// ---------------------------------------------------------------------------

export interface AIEngineHealthReport {
  healthy: boolean;
  engine_name: string;
  reason_text: string;
  capabilities: string[];
}

export interface AIClientInterface {
  provider_name: string;
  default_model: string;
  execute_call(
    providerPayload: Record<string, unknown>,
    options?: { model?: string; timeoutMs?: number },
  ): Promise<Record<string, unknown>> | Record<string, unknown>;
  health_check?(): AIEngineHealthReport | { healthy?: boolean; status?: string; reason_text?: string };
  close?(): Promise<void> | void;
}

export interface ModularParserInterface {
  parser_name: string;
  parse_pre?(payload: Record<string, unknown>): Record<string, unknown>;
  parse_post?(response: Record<string, unknown>): Record<string, unknown>;
}

export interface RendererInterface {
  renderer_name: string;
  output_format: string;
  render(responseEnvelope: Record<string, unknown>): Record<string, unknown>;
}

export interface PluginInterface {
  plugin_id: string;
  stage: "pre" | "post" | "render";
  process(envelope: Record<string, unknown>): Record<string, unknown>;
}

// ---------------------------------------------------------------------------
// Tier 2 Preprocessor & Postprocessor
// ---------------------------------------------------------------------------

export interface AIPreprocessorOptions {
  max_input_tokens?: number;
  default_system_instruction?: string;
  strip_control_xml?: boolean;
  modular_parser?: ModularParserInterface | null;
}

export class AIPreprocessor {
  public readonly max_input_tokens: number;
  public readonly default_system_instruction: string;
  public readonly strip_control_xml: boolean;
  public readonly modular_parser: ModularParserInterface | null;

  constructor(options: AIPreprocessorOptions = {}) {
    this.max_input_tokens = options.max_input_tokens ?? 128000;
    this.default_system_instruction = options.default_system_instruction ?? "";
    this.strip_control_xml = options.strip_control_xml ?? true;
    this.modular_parser = options.modular_parser ?? null;
  }

  public process(normalizedPayload: Record<string, unknown>): Record<string, unknown> {
    let out: Record<string, unknown> = { ...normalizedPayload };
    if (this.modular_parser?.parse_pre) {
      out = this.modular_parser.parse_pre(out);
    }

    let prompt = String(out.prompt ?? "");
    if (!prompt.trim() && !out.messages) {
      throw new AIException(ERR_AI_PREPROCESS_REJECTED, "Empty prompt buffer rejected by preprocessor.");
    }
    if (prompt.includes("<system_config>") && !prompt.includes("</system_config>")) {
      throw new AIException(ERR_AI_XML_PARSE_FAILED, "Unclosed <system_config> block in prompt.");
    }

    const xmlBlocks = extract_xml_blocks(prompt);
    const sysParts: string[] = [];
    if (this.default_system_instruction.trim()) sysParts.push(this.default_system_instruction.trim());
    if (out.system_instruction) sysParts.push(String(out.system_instruction).trim());
    if (xmlBlocks.system_config) sysParts.push(...xmlBlocks.system_config);
    if (sysParts.length > 0) {
      out.system_instruction = sysParts.filter(Boolean).join("\n\n");
    }

    if (this.strip_control_xml && xmlBlocks.system_config) {
      prompt = strip_xml_blocks(prompt, ["system_config"]);
    }
    out.prompt = prompt.trim();
    out._xml_blocks = xmlBlocks;

    const totalText = `${out.system_instruction ?? ""}\n${out.prompt}`;
    const estimated = estimate_tokens(totalText);
    const limit = Number(out.max_input_tokens ?? this.max_input_tokens);
    if (estimated > limit) {
      throw new AIException(
        ERR_AI_TOKEN_LIMIT_EXCEEDED,
        `Estimated input tokens (${estimated}) exceed limit (${limit}).`,
      );
    }
    out._estimated_input_tokens = estimated;
    return out;
  }
}

export interface AIPostprocessorOptions {
  redact_api_keys?: boolean;
  unwrap_xml_tag?: string | null;
  blocked_patterns?: Array<string | RegExp>;
}

export class AIPostprocessor {
  public readonly redact_api_keys: boolean;
  public readonly unwrap_xml_tag: string | null;
  public readonly blocked_patterns: RegExp[];

  constructor(options: AIPostprocessorOptions = {}) {
    this.redact_api_keys = options.redact_api_keys ?? true;
    this.unwrap_xml_tag = options.unwrap_xml_tag ?? null;
    this.blocked_patterns = (options.blocked_patterns ?? []).map((p) =>
      p instanceof RegExp ? p : new RegExp(p),
    );
  }

  public process(normalizedResponse: Record<string, unknown>, expectedFormat = "text"): Record<string, unknown> {
    const out: Record<string, unknown> = { ...normalizedResponse };
    let text = String(out.text ?? "").trim();
    const toolCalls = Array.isArray(out.tool_calls) ? out.tool_calls : [];

    if (!text && toolCalls.length === 0) {
      throw new AIException(ERR_AI_POSTPROCESS_REJECTED, "Provider returned an empty response text.");
    }

    for (const pattern of this.blocked_patterns) {
      if (pattern.test(text)) {
        throw new AIException(ERR_AI_SANITIZER_BLOCKED, "Response matched blocked sanitizer pattern.");
      }
    }

    if (this.redact_api_keys) {
      text = redact_provider_error_text(text, Math.max(text.length + 64, 500));
    }

    if (this.unwrap_xml_tag) {
      const blocks = extract_xml_blocks(text);
      if (blocks[this.unwrap_xml_tag]?.length) {
        text = blocks[this.unwrap_xml_tag][0];
      }
    }

    out.text = text;
    out.xml_blocks = extract_xml_blocks(text);

    if (expectedFormat.toLowerCase() === "json") {
      const parsed = extract_json_payload(text);
      if (parsed === null) {
        throw new AIException(
          ERR_AI_OUTPUT_VALIDATION_FAILED,
          "Expected JSON output but response could not be parsed as JSON.",
        );
      }
      out.structured_data = parsed;
    }
    return out;
  }
}

// ---------------------------------------------------------------------------
// Tier 1 Translator (BEJSON <-> Gemini Wire Payload)
// ---------------------------------------------------------------------------

export class AITranslator {
  public to_provider_payload(provider: string, normalizedRequest: Record<string, unknown>): Record<string, unknown> {
    const cleanProvider = String(provider ?? "").trim().toLowerCase();
    if (cleanProvider === "geminirest" || cleanProvider === "gemini" || cleanProvider === "proxy") {
      const prompt = String(normalizedRequest.prompt ?? "");
      const systemInstruction = String(normalizedRequest.system_instruction ?? "").trim();
      const generationConfig: Record<string, unknown> = {};
      if (typeof normalizedRequest.temperature === "number") {
        generationConfig.temperature = normalizedRequest.temperature;
      }
      if (typeof normalizedRequest.top_p === "number") {
        generationConfig.topP = normalizedRequest.top_p;
      }
      if (typeof normalizedRequest.top_k === "number") {
        generationConfig.topK = normalizedRequest.top_k;
      }
      if (typeof normalizedRequest.max_tokens === "number") {
        generationConfig.maxOutputTokens = normalizedRequest.max_tokens;
      }
      if (Array.isArray(normalizedRequest.stop_sequences) && normalizedRequest.stop_sequences.length > 0) {
        generationConfig.stopSequences = normalizedRequest.stop_sequences;
      }
      const wire: Record<string, unknown> = {
        contents: [{ role: "user", parts: [{ text: prompt }] }],
        generationConfig,
      };
      if (systemInstruction) {
        wire.systemInstruction = { parts: [{ text: systemInstruction }] };
      }
      return wire;
    }
    throw new AIException(ERR_AI_UNKNOWN_PROVIDER, `Unsupported provider "${provider}"`);
  }

  public from_provider_response(
    provider: string,
    rawResponse: Record<string, unknown>,
    model = DEFAULT_TEXT_MODEL_ID,
  ): Record<string, unknown> {
    const cleanProvider = String(provider ?? "").trim().toLowerCase();
    if (cleanProvider === "geminirest" || cleanProvider === "gemini" || cleanProvider === "proxy") {
      if (typeof rawResponse.text === "string") {
        return {
          provider: cleanProvider,
          model: Resolve_Model_Identifier(model),
          text: rawResponse.text,
          finish_reason: String(rawResponse.finish_reason ?? "STOP"),
          usage: (rawResponse.usage as Record<string, unknown>) ?? {},
          tool_calls: Array.isArray(rawResponse.tool_calls) ? rawResponse.tool_calls : [],
        };
      }
      const candidates = Array.isArray(rawResponse.candidates) ? rawResponse.candidates : [];
      const first = (candidates[0] as Record<string, unknown> | undefined) ?? {};
      const content = (first.content as Record<string, unknown> | undefined) ?? {};
      const parts = Array.isArray(content.parts) ? (content.parts as Array<Record<string, unknown>>) : [];
      const text = parts
        .map((p) => (typeof p.text === "string" ? p.text : ""))
        .filter(Boolean)
        .join("\n");
      const usageMeta = (rawResponse.usageMetadata as Record<string, unknown> | undefined) ?? {};
      return {
        provider: cleanProvider,
        model: Resolve_Model_Identifier(model),
        text,
        finish_reason: String(first.finishReason ?? "STOP"),
        usage: {
          prompt_tokens: Number(usageMeta.promptTokenCount ?? 0),
          output_tokens: Number(usageMeta.candidatesTokenCount ?? 0),
          total_tokens: Number(usageMeta.totalTokenCount ?? 0),
        },
        tool_calls: [],
      };
    }
    throw new AIException(ERR_AI_TRANSLATION_FAILED, `Cannot normalize response for provider "${provider}"`);
  }

  public to_bejson_105_response(normalizedResponse: Record<string, unknown>): BEJSON105Document {
    return build_bejson_105_ai_response({
      provider: String(normalizedResponse.provider ?? "geminirest"),
      model: String(normalizedResponse.model ?? DEFAULT_TEXT_MODEL_ID),
      text: String(normalizedResponse.text ?? ""),
      finish_reason: String(normalizedResponse.finish_reason ?? "STOP"),
      usage: (normalizedResponse.usage as Record<string, unknown>) ?? {},
      structured_data: normalizedResponse.structured_data,
      interaction_id: String(normalizedResponse.interaction_id ?? ""),
      rendered_output: typeof normalizedResponse.rendered_output === "string" ? normalizedResponse.rendered_output : null,
      rendered_format: String(normalizedResponse.rendered_format ?? ""),
    });
  }
}

// ---------------------------------------------------------------------------
// Multi-Engine Router & Dispatcher
// ---------------------------------------------------------------------------

export class AICoreRouter {
  private readonly registry = new Map<string, AIClientInterface[]>();
  private readonly active = new Map<string, AIClientInterface>();

  public registerSlot(slotName: string, engines: AIClientInterface[]): void {
    const cleanSlot = String(slotName ?? "").trim();
    if (!cleanSlot || engines.length === 0) {
      throw new AIException(ERR_AI_ENGINE_SWITCH_FAILED, "Slot name and non-empty engines array required.");
    }
    this.registry.set(cleanSlot, [...engines]);
    this.active.delete(cleanSlot);
  }

  public resolve(slotName: string): AIClientInterface {
    const cleanSlot = String(slotName ?? "").trim();
    const existing = this.active.get(cleanSlot);
    if (existing) return existing;

    const candidates = this.registry.get(cleanSlot) ?? [];
    for (const candidate of candidates) {
      const report = candidate.health_check ? candidate.health_check() : { healthy: true };
      const isHealthy = "healthy" in report ? Boolean(report.healthy) : report.status !== "unhealthy";
      if (isHealthy) {
        this.active.set(cleanSlot, candidate);
        return candidate;
      }
    }
    throw new AIException(ERR_AI_NO_HEALTHY_ENGINE, `No healthy AI_Core engine available for slot "${cleanSlot}".`);
  }

  public async swap(slotName: string, candidate: AIClientInterface): Promise<AIClientInterface> {
    const cleanSlot = String(slotName ?? "").trim();
    const report = candidate.health_check ? candidate.health_check() : { healthy: true };
    const isHealthy = "healthy" in report ? Boolean(report.healthy) : report.status !== "unhealthy";
    if (!isHealthy) {
      throw new AIException(ERR_AI_ENGINE_SWITCH_FAILED, `Candidate "${candidate.provider_name}" failed health check.`);
    }
    const previous = this.active.get(cleanSlot);
    this.active.set(cleanSlot, candidate);
    if (previous && previous !== candidate && previous.close) {
      await previous.close();
    }
    return candidate;
  }

  public reset(slotName?: string): void {
    if (slotName) {
      this.active.delete(slotName.trim());
    } else {
      this.active.clear();
    }
  }
}

export class AIDispatcher {
  private readonly providers = new Map<string, AIClientInterface>();
  public readonly preprocessor: AIPreprocessor;
  public readonly postprocessor: AIPostprocessor;
  public readonly translator: AITranslator;

  constructor(options?: {
    preprocessor?: AIPreprocessor;
    postprocessor?: AIPostprocessor;
    translator?: AITranslator;
  }) {
    this.preprocessor = options?.preprocessor ?? new AIPreprocessor();
    this.postprocessor = options?.postprocessor ?? new AIPostprocessor();
    this.translator = options?.translator ?? new AITranslator();
  }

  public register_provider(client: AIClientInterface): void {
    this.providers.set(client.provider_name.trim().toLowerCase(), client);
  }

  public list_providers(): string[] {
    return Array.from(this.providers.keys());
  }

  public async dispatch(payload: Record<string, unknown>): Promise<Record<string, unknown>> {
    const normalized = normalize_inbound_payload(payload);
    const preprocessed = this.preprocessor.process(normalized);
    const providerKey = String(preprocessed.provider ?? "geminirest").trim().toLowerCase();
    const client = this.providers.get(providerKey);
    if (!client) {
      throw new AIException(ERR_AI_PROVIDER_NOT_REGISTERED, `Provider "${providerKey}" is not registered.`);
    }

    const targetModel = Resolve_Model_Identifier(String(preprocessed.model ?? client.default_model ?? DEFAULT_TEXT_MODEL_ID));
    const wirePayload = this.translator.to_provider_payload(providerKey, preprocessed);

    try {
      const rawResponse = await client.execute_call(wirePayload, { model: targetModel });
      const normalizedResponse = this.translator.from_provider_response(providerKey, rawResponse, targetModel);
      const expectedFormat = String(preprocessed.response_format ?? "text");
      const cleaned = this.postprocessor.process(normalizedResponse, expectedFormat);
      cleaned.bejson_105 = this.translator.to_bejson_105_response(cleaned);
      return cleaned;
    } catch (err) {
      if (err instanceof AIException) throw err;
      throw new AIException(ERR_AI_DISPATCH_FAILED, redact_provider_error_text(err));
    }
  }
}

// ---------------------------------------------------------------------------
// Response Accessor Helpers (Name_Case Parity)
// ---------------------------------------------------------------------------

export function Get_Response_Text(responsePayload: Record<string, unknown>): string {
  return String(responsePayload?.text ?? "");
}

export function Get_Response_JSON(responsePayload: Record<string, unknown>): unknown | null {
  return responsePayload?.structured_data ?? extract_json_payload(Get_Response_Text(responsePayload));
}

export function Get_Response_Usage(responsePayload: Record<string, unknown>): Record<string, number> {
  const usage = (responsePayload?.usage as Record<string, unknown> | undefined) ?? {};
  return {
    prompt_tokens: Number(usage.prompt_tokens ?? 0),
    output_tokens: Number(usage.output_tokens ?? 0),
    total_tokens: Number(usage.total_tokens ?? 0),
  };
}

export function Get_Interaction_ID(responsePayload: Record<string, unknown>): string {
  return String(responsePayload?.interaction_id ?? "");
}

export function Get_Tool_Calls(responsePayload: Record<string, unknown>): Array<Record<string, unknown>> {
  return Array.isArray(responsePayload?.tool_calls) ? (responsePayload.tool_calls as Array<Record<string, unknown>>) : [];
}

export function Get_Rendered_Output(responsePayload: Record<string, unknown>): string {
  return String(responsePayload?.rendered_output ?? responsePayload?.text ?? "");
}

// ---------------------------------------------------------------------------
// Context Bubble Proportional Budget Allocator (Parity of context_bubble)
// ---------------------------------------------------------------------------

export interface BubbleAllotmentItem {
  name: string;
  pct: number;
  text: string;
  rank?: number;
  keep?: "head" | "tail";
}

export interface BubbleAllocatedEntry {
  budget: number;
  used: number;
  truncated: boolean;
  text: string;
}

export function ai_bubble_allocate(
  totalChars: number,
  items: BubbleAllotmentItem[],
): Record<string, BubbleAllocatedEntry> {
  const safeTotal = Math.max(0, Math.floor(totalChars));
  const active = items.filter((item) => item && item.name.trim());
  const pctSum = active.reduce((acc, it) => acc + Math.max(0, Number(it.pct) || 0), 0);
  const result: Record<string, BubbleAllocatedEntry> = {};

  for (const item of active) {
    const share = pctSum > 0 ? Math.max(0, Number(item.pct) || 0) / pctSum : 1 / Math.max(1, active.length);
    const budget = Math.floor(safeTotal * share);
    const cleanText = String(item.text ?? "");
    const truncated = cleanText.length > budget;
    let finalText = cleanText;
    if (truncated) {
      finalText = item.keep === "tail" ? cleanText.slice(cleanText.length - budget) : cleanText.slice(0, budget);
    }
    result[item.name.trim()] = {
      budget,
      used: finalText.length,
      truncated,
      text: finalText,
    };
  }
  return result;
}
