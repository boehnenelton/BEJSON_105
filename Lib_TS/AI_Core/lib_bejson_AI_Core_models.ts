/**
 * Library:         lib_bejson_AI_Core_models.ts
 * Family:          AI_Core
 * Module Purpose:  Modern Gemini and Multi-AI Model Taxonomy Registry (Name_Case Constants & Resolver)
 * Architecture:    BEJSON 105 Multi-AI Gateway (Tier 1: Service Abstractor & Catalog)
 * Version:         2.0.1
 * Release_Version: 320
 * Date:            2026-12-16
 * Author:          Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
 * Format_Creator:  Elton Boehnen
 * RELATIONAL_ID:   a61488ad-1b88-4bef-ae0f-fad4a3190532
 */

export const VERSION = "2.0.1";

// ---------------------------------------------------------------------------
// Canonical Name_Case Model Identifiers (Parity with BEJSON_105 Lib_PY/AI_Core)
// ---------------------------------------------------------------------------
export const Gemini_3_1_Flash_Lite = "gemini-3.1-flash-lite";
export const Gemini_3_5_Flash_Lite = "gemini-3.5-flash-lite";
export const Gemini_3_6_Flash = "gemini-3.6-flash";
export const Gemini_3_7_Flash = "gemini-3.7-flash";
export const Gemini_3_8_Flash = "gemini-3.8-flash";
export const Gemini_4_Argon = "gemini-4-argon";
export const Gemini_4_Hydrogen = "gemini-4-hydrogen";
export const Gemini_Flash_Lite_Latest = "gemini-flash-lite-latest";
export const Gemini_Flash_Latest = "gemini-flash-latest";
export const Gemini_Pro_Latest = "gemini-pro-latest";
export const Gemma_4_31B = "gemma-4-31b-it";
export const Antigravity_Preview_Latest = "antigravity-preview-latest";

export const DEFAULT_TEXT_MODEL_ID = Gemini_3_8_Flash;
export const DEFAULT_TEXT_MODEL = DEFAULT_TEXT_MODEL_ID;

export const ACTIVE_TEXT_MODELS_REGISTRY: Readonly<Record<string, string>> = Object.freeze({
  Gemini_3_1_Flash_Lite,
  Gemini_3_5_Flash_Lite,
  Gemini_3_6_Flash,
  Gemini_3_7_Flash,
  Gemini_3_8_Flash,
  Gemini_4_Argon,
  Gemini_4_Hydrogen,
  Gemini_Flash_Lite_Latest,
  Gemini_Flash_Latest,
  Gemini_Pro_Latest,
  Gemma_4_31B,
  Antigravity_Preview_Latest,
});

/**
 * Resolve a Name_Case or string alias to its canonical Gemini model identifier.
 * Example: 'Gemini_3_1_Flash_Lite' -> 'gemini-3.1-flash-lite'
 */
export function Resolve_Model_Identifier(requestedModelNameToken: string): string {
  const cleaned = String(requestedModelNameToken ?? "").trim();
  if (!cleaned) return DEFAULT_TEXT_MODEL;

  if (Object.prototype.hasOwnProperty.call(ACTIVE_TEXT_MODELS_REGISTRY, cleaned)) {
    return ACTIVE_TEXT_MODELS_REGISTRY[cleaned];
  }

  const normalized = cleaned.toLowerCase().replace(/[_ ]+/g, "-");
  for (const [canonicalKey, canonicalModelId] of Object.entries(ACTIVE_TEXT_MODELS_REGISTRY)) {
    if (canonicalModelId === normalized || canonicalKey.toLowerCase().replace(/_/g, "-") === normalized) {
      return canonicalModelId;
    }
  }

  if (cleaned.startsWith("models/")) {
    return cleaned.slice("models/".length);
  }
  return cleaned;
}

/**
 * Return list of confirmed modern active Gemini models.
 */
export function List_Active_Gemini_Models(): string[] {
  return Object.values(ACTIVE_TEXT_MODELS_REGISTRY);
}
