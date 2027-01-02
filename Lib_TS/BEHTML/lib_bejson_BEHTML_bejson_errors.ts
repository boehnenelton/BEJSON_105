/**
 * Library:         lib_bejson_BEHTML_bejson_errors.ts
 * Family:          BEHTML
 * Module Purpose:  BEHTML family error registry (300-329), identical to the Python and JS registries.
 * Architecture:    BEHTML on BEJSON 105 (TypeScript port of the JS/Python reference): one 105 table, one row per placed element, X0-X7 lanes, Ry=32px rows, Rz=32px layers; all field access by field name, never by position.
 * Version:         1.1.1
 * Release_Version: 350
 * Date:            2026-12-19
 * Author:          Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
 * Format_Creator:  Elton Boehnen
 * RELATIONAL_ID:   4a5ac455-3627-4c2e-b1aa-f19c1ce440a8
 */
export const BEHTML_ERRORS: Readonly<Record<string, number>> = Object.freeze({
  E_BEHTML_NOT_BEJSON: 300, E_BEHTML_SCHEMA_MISMATCH: 301, E_BEHTML_MISSING_ELEMENT_ID: 302,
  E_BEHTML_DUPLICATE_ELEMENT_ID: 303, E_BEHTML_INVALID_Y_INDEX: 304, E_BEHTML_INVALID_X_ADDRESS: 305,
  E_BEHTML_X_SPAN_OVERFLOW: 306, E_BEHTML_INVALID_Y_SPAN: 307, E_BEHTML_MATRIX_SHATTERED: 308,
  E_BEHTML_INVALID_ELEMENT_TYPE: 309, E_BEHTML_PARENT_NOT_FOUND: 310, E_BEHTML_INVALID_BEM_MODIFIER: 311,
  E_BEHTML_PALETTE_VIOLATION: 312, E_BEHTML_ELEMENT_NOT_FOUND: 313, E_BEHTML_INVALID_CONTENT_KIND: 314,
  E_BEHTML_INVALID_URL: 315, E_BEHTML_MISSING_FIELD_BINDING: 316, E_BEHTML_OVERLAP_DETECTED: 317,
  E_BEHTML_RENDER_FAILED: 318,
  E_BEHTML_Z_INVALID_DEPTH: 319, E_BEHTML_Z_LAYER_COLLISION: 320,
  W_BEHTML_Z_NESTING_NOT_ABOVE: 321, W_BEHTML_Z_SEMANTIC_MISMATCH: 322, W_BEHTML_Z_SKIPPED_LAYER: 323,
  W_BEHTML_Z_MISSING_SCRIM: 324, W_BEHTML_Z_LAYER_CROWDED: 325, W_BEHTML_Z_HALF_CONTENT_MISMATCH: 326,
  W_BEHTML_Z_CHROME_SCROLLS: 327, E_BEHTML_PARENT_CYCLE: 328, E_BEHTML_LIMIT_EXCEEDED: 329
});
export const BEHTML_ERROR_NAMES: Readonly<Record<number, string>> = Object.freeze(Object.fromEntries(Object.entries(BEHTML_ERRORS).map(([k, v]) => [v, k])));
export function behtml_errors_name_of(code: number): string { return BEHTML_ERROR_NAMES[code] || "UNKNOWN"; }
