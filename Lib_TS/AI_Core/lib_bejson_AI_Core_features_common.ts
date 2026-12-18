/**
 * Library:         lib_bejson_AI_Core_features_common.ts
 * Family:          AI_Core
 * Module Purpose:  Tier 2 Shared Validation, XML/JSON Extraction, Token Estimation & BEJSON 105 Envelope Helpers
 * Architecture:    BEJSON 105 Multi-AI Gateway (Tier 2: Model Features & Gates)
 * Version:         2.0.1
 * Release_Version: 320
 * Date:            2026-12-16
 * Author:          Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
 * Format_Creator:  Elton Boehnen
 * RELATIONAL_ID:   be6729fb-0ed6-498f-af35-12726a5cdb05
 */

import {
  core_add_record,
  core_field_map,
  core_new_document,
  type BEJSON105Document,
} from "./lib_bejson_AI_Core_core_bridge";
import {
  AIException,
  ERR_AI_INVALID_PAYLOAD,
  ERR_AI_SCHEMA_MISMATCH,
} from "./lib_bejson_AI_Core_errors";
import { DEFAULT_TEXT_MODEL_ID } from "./lib_bejson_AI_Core_models";

export const VERSION = "2.0.1";
export const MAX_PROVIDER_ERROR_TEXT_CHARS = 500;
export { DEFAULT_TEXT_MODEL_ID };

const API_KEY_LEAK_RE = /AIza[0-9A-Za-z\-_]{20,}/g;
const XML_TAG_RE = /<([a-zA-Z_][a-zA-Z0-9_-]*)>([\s\S]*?)<\/\1>/g;
const CODE_FENCE_JSON_RE = /```(?:json)?\s*\n?([\s\S]*?)\n?```/gi;

export function redact_provider_error_text(
  rawErrorText: unknown,
  maxChars = MAX_PROVIDER_ERROR_TEXT_CHARS,
): string {
  const redacted = String(rawErrorText ?? "").replace(API_KEY_LEAK_RE, "[REDACTED_API_KEY]");
  if (redacted.length > maxChars) {
    return `${redacted.slice(0, maxChars)} [truncated]`;
  }
  return redacted;
}

/**
 * Fast heuristic token estimator (~4 chars per token).
 */
export function estimate_tokens(text: string): number {
  if (!text) return 0;
  return Math.max(1, Math.floor((text.length + 3) / 4));
}

/**
 * Extract top-level `<tag>...</tag>` blocks into a map of tag -> list of inner strings.
 */
export function extract_xml_blocks(text: string): Record<string, string[]> {
  const blocks: Record<string, string[]> = {};
  if (!text) return blocks;
  XML_TAG_RE.lastIndex = 0;
  let match: RegExpExecArray | null;
  while ((match = XML_TAG_RE.exec(text)) !== null) {
    const tag = match[1];
    const body = match[2].trim();
    if (!blocks[tag]) blocks[tag] = [];
    blocks[tag].push(body);
  }
  return blocks;
}

/**
 * Remove specified XML tag blocks (or all matched XML blocks if tags is omitted).
 */
export function strip_xml_blocks(text: string, tags?: string[] | null): string {
  if (!text) return "";
  if (!tags) {
    return text.replace(XML_TAG_RE, "").trim();
  }
  const tagSet = new Set(tags);
  return text.replace(XML_TAG_RE, (full, tagName: string) => (tagSet.has(tagName) ? "" : full)).trim();
}

/**
 * Attempt to parse raw JSON or a ```json ... ``` fenced block from model output.
 */
export function extract_json_payload(text: string): unknown | null {
  if (!text) return null;
  const stripped = text.trim();
  try {
    return JSON.parse(stripped);
  } catch {
    // Fall through to fenced extraction
  }
  CODE_FENCE_JSON_RE.lastIndex = 0;
  let match: RegExpExecArray | null;
  while ((match = CODE_FENCE_JSON_RE.exec(stripped)) !== null) {
    const candidate = match[1].trim();
    try {
      return JSON.parse(candidate);
    } catch {
      continue;
    }
  }
  return null;
}

const REQUEST_FIELDS: ReadonlyArray<readonly [string, string]> = [
  ["provider", "string"],
  ["model", "string"],
  ["system_instruction", "string"],
  ["prompt", "string"],
  ["temperature", "number"],
  ["max_tokens", "integer"],
  ["response_format", "string"],
];

const RESPONSE_FIELDS: ReadonlyArray<readonly [string, string]> = [
  ["provider", "string"],
  ["model", "string"],
  ["text", "string"],
  ["finish_reason", "string"],
  ["usage_json", "string"],
  ["structured_json", "string"],
  ["interaction_id", "string"],
  ["rendered_output", "string"],
  ["rendered_format", "string"],
  ["turn_continuation_json", "string"],
];

export interface BuildAIRequestOptions {
  prompt: string;
  provider?: string;
  model?: string;
  system_instruction?: string;
  temperature?: number;
  max_tokens?: number;
  response_format?: string;
}

export function build_bejson_105_ai_request(opts: BuildAIRequestOptions): BEJSON105Document {
  const doc = core_new_document("105", "AI_Request", REQUEST_FIELDS);
  core_add_record(doc, {
    provider: opts.provider ?? "geminirest",
    model: opts.model ?? DEFAULT_TEXT_MODEL_ID,
    system_instruction: opts.system_instruction ?? "",
    prompt: opts.prompt,
    temperature: Number(opts.temperature ?? 0.7),
    max_tokens: Math.round(Number(opts.max_tokens ?? 2048)),
    response_format: opts.response_format ?? "text",
  });
  return doc;
}

export interface BuildAIResponseOptions {
  provider: string;
  model: string;
  text: string;
  finish_reason?: string;
  usage?: Record<string, unknown>;
  structured_data?: unknown;
  interaction_id?: string;
  rendered_output?: string | null;
  rendered_format?: string;
  turn_continuation_command?: Record<string, unknown> | null;
}

export function build_bejson_105_ai_response(opts: BuildAIResponseOptions): BEJSON105Document {
  const doc = core_new_document("105", "AI_Response", RESPONSE_FIELDS);
  core_add_record(doc, {
    provider: opts.provider,
    model: opts.model,
    text: opts.text,
    finish_reason: opts.finish_reason ?? "STOP",
    usage_json: JSON.stringify(opts.usage ?? {}),
    structured_json: opts.structured_data !== undefined && opts.structured_data !== null ? JSON.stringify(opts.structured_data) : "",
    interaction_id: opts.interaction_id ?? "",
    rendered_output: opts.rendered_output ?? "",
    rendered_format: opts.rendered_format ?? "",
    turn_continuation_json: opts.turn_continuation_command ? JSON.stringify(opts.turn_continuation_command) : "",
  });
  return doc;
}

/**
 * Accept either a plain object request or a Format 105 BEJSON AI_Request document
 * and return a normalized internal request dictionary (using O(1) Field Map Cache).
 */
export function normalize_inbound_payload(payload: Record<string, unknown>): Record<string, unknown> {
  if (!payload || typeof payload !== "object" || Array.isArray(payload)) {
    throw new AIException(ERR_AI_INVALID_PAYLOAD, "Inbound payload must be an object.");
  }

  if ("Fields" in payload && "Values" in payload) {
    const fmtVer = String(payload.Format_Version ?? "").trim();
    if (fmtVer && fmtVer !== "105") {
      throw new AIException(ERR_AI_SCHEMA_MISMATCH, `Expected BEJSON Format_Version '105', got '${fmtVer}'.`);
    }
    const fields = payload.Fields;
    const values = payload.Values;
    if (!Array.isArray(fields) || !Array.isArray(values) || values.length === 0) {
      throw new AIException(ERR_AI_SCHEMA_MISMATCH, "BEJSON 105 AI_Request requires non-empty Fields and Values.");
    }
    const row = values[0];
    if (!Array.isArray(row) || row.length !== fields.length + 1) {
      throw new AIException(
        ERR_AI_SCHEMA_MISMATCH,
        "BEJSON 105 row must include reserved record_uuid at index 0 (+1 offset).",
      );
    }
    const fieldMap = core_field_map(payload);
    const norm: Record<string, unknown> = { _record_uuid: row[0] };
    for (const [fieldName, colIdx] of Object.entries(fieldMap)) {
      norm[fieldName] = row[colIdx];
    }
    return norm;
  }

  if (!("prompt" in payload) && !("messages" in payload)) {
    throw new AIException(ERR_AI_INVALID_PAYLOAD, "Request payload must include 'prompt' or 'messages'.");
  }
  return { ...payload };
}
