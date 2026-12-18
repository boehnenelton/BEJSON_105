/**
 * Library:         lib_bejson_AI_Core_errors.ts
 * Family:          AI_Core
 * Module Purpose:  Centralized AI_Core Error Code Registry (200-249) and AIException Class
 * Architecture:    BEJSON 105 Multi-AI Gateway (TypeScript Parity of Lib_PY/AI_Core)
 * Version:         2.0.0
 * Release_Version: 320
 * Date:            2026-12-16
 * Author:          Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
 * Format_Creator:  Elton Boehnen
 * RELATIONAL_ID:   b7a90f1a-b7d3-4540-88f1-9e499484cb6a
 */

export const VERSION = "2.0.0";

// ---------------------------------------------------------------------------
// AI Provider Interfaces & Model Dispatch (200 - 249)
// Policy §4.6: No raw integers in application logic; import named constants.
// ---------------------------------------------------------------------------

export const ERR_AI_SUCCESS = 0;

// General & Dispatcher Errors (200 - 209)
export const ERR_AI_BASE = 200;
export const ERR_AI_INVALID_PAYLOAD = 201;
export const ERR_AI_SCHEMA_MISMATCH = 202;
export const ERR_AI_UNKNOWN_PROVIDER = 203;
export const ERR_AI_PROVIDER_NOT_REGISTERED = 204;
export const ERR_AI_DISPATCH_FAILED = 205;
export const ERR_AI_INTENT_UNRESOLVED = 206;

// Core Dependency & Document I/O Errors (207 - 209, 225 - 226)
export const ERR_AI_CORE_DEP_UNAVAILABLE = 207;
export const ERR_AI_FAMILY_VALIDATION_FAILED = 208;
export const ERR_AI_DOCUMENT_INVALID = 209;

// Translator & Pipeline Gate Errors (210 - 219)
export const ERR_AI_TRANSLATION_FAILED = 210;
export const ERR_AI_PREPROCESS_REJECTED = 211;
export const ERR_AI_TOKEN_LIMIT_EXCEEDED = 212;
export const ERR_AI_XML_PARSE_FAILED = 213;
export const ERR_AI_POSTPROCESS_REJECTED = 214;
export const ERR_AI_OUTPUT_VALIDATION_FAILED = 215;
export const ERR_AI_SANITIZER_BLOCKED = 216;
export const ERR_AI_TOOLING_DISABLED = 217;
export const ERR_AI_TOOLING_SYSTEM_NOT_FOUND = 218;
export const ERR_AI_TOOL_EXECUTION_FAILED = 219;

// Security, Vault & JIT Key Errors (220 - 226)
export const ERR_AI_VAULT_NOT_FOUND = 220;
export const ERR_AI_VAULT_PARSE_FAILED = 221;
export const ERR_AI_KEY_MISSING = 222;
export const ERR_AI_KEY_EXHAUSTED = 223;
export const ERR_AI_KEY_INJECTION_FAILED = 224;
export const ERR_AI_DOCUMENT_WRITE_FAILED = 225;
export const ERR_AI_FREEZE_MANIFEST_MISMATCH = 226;

// Provider Transport & HTTP REST Errors (227 - 235)
export const ERR_AI_HTTP_TIMEOUT = 227;
export const ERR_AI_HTTP_AUTH_FAILED = 228;
export const ERR_AI_HTTP_RATE_LIMITED = 229;
export const ERR_AI_HTTP_BAD_RESPONSE = 230;
export const ERR_AI_HTTP_NETWORK_ERROR = 231;
export const ERR_AI_PROVIDER_ERROR = 232;
export const ERR_AI_INTERACTION_STATE_INVALID = 233;
export const ERR_AI_RENDERER_NOT_FOUND = 234;
export const ERR_AI_RENDERER_FAILED = 235;

// Plugin Registry Errors (236 - 244)
export const ERR_AI_PLUGIN_BASE = 236;
export const ERR_AI_PLUGIN_MANIFEST_INVALID = 237;
export const ERR_AI_PLUGIN_DUPLICATE = 238;
export const ERR_AI_PLUGIN_NOT_FOUND = 239;
export const ERR_AI_PLUGIN_STAGE_INVALID = 240;
export const ERR_AI_PLUGIN_LOAD_FAILED = 241;
export const ERR_AI_PLUGIN_UNTRUSTED_DIRECTORY = 242;
export const ERR_AI_PLUGIN_CORE_VERSION_INCOMPATIBLE = 243;
export const ERR_AI_PLUGIN_EXECUTION_FAILED = 244;

// Multi-engine router codes (245 & 249)
export const ERR_AI_ENGINE_SWITCH_FAILED = 245;

// Profile Errors (246 - 248)
export const ERR_AI_PROFILE_INVALID = 246;
export const ERR_AI_PROFILE_NOT_FOUND = 247;
export const ERR_AI_PROFILE_MIGRATION_FAILED = 248;

export const ERR_AI_NO_HEALTHY_ENGINE = 249;

export const ERROR_DESCRIPTIONS: Readonly<Record<number, string>> = Object.freeze({
  [ERR_AI_SUCCESS]: "Operation completed successfully.",
  [ERR_AI_BASE]: "Unspecified AI family error.",
  [ERR_AI_INVALID_PAYLOAD]: "The provided AI request or response payload is invalid.",
  [ERR_AI_SCHEMA_MISMATCH]: "Payload structure does not match BEJSON 105 AI schema.",
  [ERR_AI_UNKNOWN_PROVIDER]: "Requested AI service provider is not supported.",
  [ERR_AI_PROVIDER_NOT_REGISTERED]: "No client driver registered for the target provider.",
  [ERR_AI_DISPATCH_FAILED]: "Dispatcher failed to route or complete the AI request.",
  [ERR_AI_INTENT_UNRESOLVED]: "Unable to resolve target provider or intent from payload.",
  [ERR_AI_TRANSLATION_FAILED]: "Failed to translate between BEJSON and provider schema.",
  [ERR_AI_PREPROCESS_REJECTED]: "Inbound payload rejected by preprocessor control gate.",
  [ERR_AI_TOKEN_LIMIT_EXCEEDED]: "Prompt buffer exceeds configured token or character limit.",
  [ERR_AI_XML_PARSE_FAILED]: "Malformed XML control block encountered during preprocessing.",
  [ERR_AI_POSTPROCESS_REJECTED]: "Outbound response rejected by postprocessor control gate.",
  [ERR_AI_OUTPUT_VALIDATION_FAILED]: "Provider response failed structured output validation.",
  [ERR_AI_SANITIZER_BLOCKED]: "Response blocked by postprocessing content sanitizer.",
  [ERR_AI_TOOLING_DISABLED]: "Tooling system is disabled by external configuration gate.",
  [ERR_AI_TOOLING_SYSTEM_NOT_FOUND]: "Requested tooling system is not registered in ToolingRegistry.",
  [ERR_AI_TOOL_EXECUTION_FAILED]: "Execution of local or client tool callable failed.",
  [ERR_AI_VAULT_NOT_FOUND]: "Environment vault or secret configuration file not found.",
  [ERR_AI_VAULT_PARSE_FAILED]: "Failed to safely parse environment vault file.",
  [ERR_AI_KEY_MISSING]: "No API key available for the target provider.",
  [ERR_AI_KEY_EXHAUSTED]: "All rotated API keys for the provider are exhausted or cooled down.",
  [ERR_AI_KEY_INJECTION_FAILED]: "JIT key injection failed during client execution.",
  [ERR_AI_HTTP_TIMEOUT]: "HTTP REST request to AI provider timed out.",
  [ERR_AI_HTTP_AUTH_FAILED]: "AI provider rejected authentication credentials (HTTP 401/403).",
  [ERR_AI_HTTP_RATE_LIMITED]: "AI provider rate limit exceeded (HTTP 429).",
  [ERR_AI_HTTP_BAD_RESPONSE]: "AI provider returned malformed or unexpected HTTP payload.",
  [ERR_AI_HTTP_NETWORK_ERROR]: "Network transport failure communicating with AI provider.",
  [ERR_AI_PROVIDER_ERROR]: "AI provider returned an application-level error.",
  [ERR_AI_INTERACTION_STATE_INVALID]: "Gemini interaction state or step sequence is invalid.",
  [ERR_AI_RENDERER_NOT_FOUND]: "Requested modular renderer is not registered in RendererRegistry.",
  [ERR_AI_ENGINE_SWITCH_FAILED]: "AI_Core engine switch failed validation or health check.",
  [ERR_AI_NO_HEALTHY_ENGINE]: "No healthy AI_Core engine available after fallback cascade.",
  [ERR_AI_RENDERER_FAILED]: "Modular post-processing renderer execution failed.",
  [ERR_AI_CORE_DEP_UNAVAILABLE]: "The main Core family (BEJSON read/write) could not be located.",
  [ERR_AI_FAMILY_VALIDATION_FAILED]: "AI_Core family validation reported violations.",
  [ERR_AI_DOCUMENT_INVALID]: "BEJSON document failed Core validation or could not be read.",
  [ERR_AI_DOCUMENT_WRITE_FAILED]: "Core atomic write of a BEJSON document failed.",
  [ERR_AI_FREEZE_MANIFEST_MISMATCH]: "AI_Core files differ from the pinned freeze manifest.",
  [ERR_AI_PLUGIN_BASE]: "Unspecified AI plugin error.",
  [ERR_AI_PLUGIN_MANIFEST_INVALID]: "Plugin manifest does not conform to the AI plugin 105a schema.",
  [ERR_AI_PLUGIN_DUPLICATE]: "A plugin with this plugin_id is already registered.",
  [ERR_AI_PLUGIN_NOT_FOUND]: "Requested plugin is not registered.",
  [ERR_AI_PLUGIN_STAGE_INVALID]: "Plugin stage must be one of pre, post, render.",
  [ERR_AI_PLUGIN_LOAD_FAILED]: "Plugin module could not be loaded or its entry class is invalid.",
  [ERR_AI_PLUGIN_UNTRUSTED_DIRECTORY]: "Plugin discovery outside the trusted extensions directory is disabled.",
  [ERR_AI_PLUGIN_CORE_VERSION_INCOMPATIBLE]: "Plugin requires a newer AI_Core plugin API than this host provides.",
  [ERR_AI_PLUGIN_EXECUTION_FAILED]: "Plugin raised while processing a pipeline stage.",
  [ERR_AI_PROFILE_INVALID]: "AI profile document does not conform to the 105 profile schema.",
  [ERR_AI_PROFILE_NOT_FOUND]: "Requested AI profile was not found.",
  [ERR_AI_PROFILE_MIGRATION_FAILED]: "104 to 105 profile conversion failed.",
});

export class AIException extends Error {
  public readonly code: number;
  public readonly description: string;
  public readonly detail: string;

  constructor(code: number, message = "") {
    const description = ERROR_DESCRIPTIONS[code] ?? "Unknown AI family error.";
    const detail = String(message ?? "").trim();
    const fullMsg = detail ? `[Error ${code}] ${description} Details: ${detail}` : `[Error ${code}] ${description}`;
    super(fullMsg);
    this.name = "AIException";
    this.code = code;
    this.description = description;
    this.detail = detail;
    Object.setPrototypeOf(this, AIException.prototype);
  }
}
