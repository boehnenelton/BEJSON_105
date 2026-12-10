/**
 * Library:         lib_bejson_BEHTML_core.js
 * Family:          BEHTML
 * Module Purpose:  Z-axis constants and math, standard layer table, element-type layer rules and the hard/soft/off rule policy (parity with the Python core).
 * Architecture:    BEHTML on BEJSON 105: one 105 table, one row per placed element, X0-X7 lanes, Ry=32px rows, Rz=32px layers; all field access by field name (field map), never by position.
 * Version:         1.0.1
 * Release_Version: 311
 * Date:            2026-12-07
 * Author:          Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
 * Format_Creator:  Elton Boehnen
 * RELATIONAL_ID:   75e1945e-5f86-4f5e-8713-3b38b16d3914
 */
"use strict";

const { BEHTML_ERRORS: E } = require("./lib_bejson_BEHTML_bejson_errors.js");

const BEHTML_RY_PX = 32, BEHTML_RZ_PX = 32, BEHTML_RZ_HALF_PX = 16, BEHTML_X_LANES = 8, BEHTML_Z_MAX_LAYER = 31;
const SEVERITY_HARD = "hard", SEVERITY_SOFT = "soft", SEVERITY_OFF = "off";

class BEHTMLError extends Error {
  constructor(code, message) { super(`[E${code}] ${message}`); this.code = code; this.detail = message; }
}

const BEHTML_Z_LAYERS = Object.freeze([
  [0, "ground", "App/site background, canvas, wallpaper"], [1, "surface", "Cards, body sections, panels, tables, media"],
  [2, "control", "Buttons, inputs, tabs, toggles, links"], [3, "chrome", "Docked header, sidebar nav, toolbar, footer"],
  [4, "overlay", "Dialogs, drawers, dropdowns, popovers"], [5, "transient", "Toasts, tooltips, context menus, drag ghost"],
  [6, "system", "Reserved: system alerts, debug overlays"]
].map(([layer, name, description]) => Object.freeze({ layer, name, description })));

function behtml_core_layer_name(z) { const s = BEHTML_Z_LAYERS.find(l => l.layer === z); return s ? s.name : `z${z}`; }

const _isInt = v => typeof v === "number" && Number.isInteger(v);
function behtml_core_z_validate(z_layer, z_half = false, max_layer = BEHTML_Z_MAX_LAYER) {
  if (!_isInt(z_layer) || z_layer < 0 || z_layer > max_layer)
    throw new BEHTMLError(E.E_BEHTML_Z_INVALID_DEPTH, `z_layer must be an integer 0-${max_layer}, got ${JSON.stringify(z_layer)}`);
  if (typeof z_half !== "boolean") throw new BEHTMLError(E.E_BEHTML_Z_INVALID_DEPTH, `z_half must be a boolean, got ${JSON.stringify(z_half)}`);
  return true;
}
function behtml_core_z_depth_px(z_layer, z_half = false) { behtml_core_z_validate(z_layer, z_half, 1e6); return z_layer * BEHTML_RZ_PX + (z_half ? BEHTML_RZ_HALF_PX : 0); }
function behtml_core_z_from_depth_px(depth) {
  if (!_isInt(depth) || depth < 0 || depth % BEHTML_RZ_HALF_PX) throw new BEHTMLError(E.E_BEHTML_Z_INVALID_DEPTH, `depth_px must be a non-negative multiple of 16, got ${JSON.stringify(depth)}`);
  return [Math.floor(depth / BEHTML_RZ_PX), depth % BEHTML_RZ_PX !== 0];
}
function behtml_core_z_index(z_layer, z_half = false) { return behtml_core_z_depth_px(z_layer, z_half); }
function behtml_core_z_css(z_layer, z_half = false, three_d = false) {
  const d = behtml_core_z_depth_px(z_layer, z_half);
  return `z-index:${d};` + (three_d ? `transform:translateZ(${d}px);` : "");
}
function behtml_core_z_scrim_slot(z_layer) {
  if (!_isInt(z_layer) || z_layer < 1) throw new BEHTMLError(E.E_BEHTML_Z_INVALID_DEPTH, `a scrim needs z_layer >= 1, got ${JSON.stringify(z_layer)}`);
  return [z_layer - 1, true];
}
function behtml_core_validate_x_address(x_start, x_span = 1) {
  if (!_isInt(x_start) || x_start < 0 || x_start >= BEHTML_X_LANES) throw new BEHTMLError(E.E_BEHTML_INVALID_X_ADDRESS, `x_start must be 0-${BEHTML_X_LANES - 1}, got ${JSON.stringify(x_start)}`);
  if (!_isInt(x_span) || x_span < 1) throw new BEHTMLError(E.E_BEHTML_X_SPAN_OVERFLOW, `x_span must be a positive integer, got ${JSON.stringify(x_span)}`);
  if (x_start + x_span > BEHTML_X_LANES) throw new BEHTMLError(E.E_BEHTML_X_SPAN_OVERFLOW, `x_start(${x_start}) + x_span(${x_span}) exceeds ${BEHTML_X_LANES} lanes`);
  return true;
}
function behtml_core_validate_y_start(y) { if (!_isInt(y) || y < 0) throw new BEHTMLError(E.E_BEHTML_INVALID_Y_INDEX, `y_start must be a non-negative integer, got ${JSON.stringify(y)}`); return true; }
function behtml_core_y_span_to_px(y_span) { if (!_isInt(y_span) || y_span < 1) throw new BEHTMLError(E.E_BEHTML_INVALID_Y_SPAN, `y_span must be a positive integer, got ${JSON.stringify(y_span)}`); return y_span * BEHTML_RY_PX; }

// element_type -> [default_layer, min_layer, max_layer]
const BEHTML_Z_TYPE_RULES = Object.freeze({
  page: [0, 0, 0], background: [0, 0, 0], canvas: [0, 0, 0],
  card: [1, 1, 5], panel: [1, 1, 5], section: [1, 1, 5], table: [1, 1, 5], media: [1, 1, 5], image: [1, 1, 5], container: [1, 1, 5], grid_cell: [1, 1, 5],
  input: [2, 2, 5], textarea: [2, 2, 5], button: [2, 2, 5], combobox: [2, 2, 5], checkbox: [2, 2, 5], radio: [2, 2, 5], toggle: [2, 2, 5], tab: [2, 2, 5], link: [2, 2, 5], label: [1, 1, 5],
  header: [3, 3, 3], sidebar: [3, 3, 3], toolbar: [3, 3, 3], footer: [3, 3, 3], hamburger_menu: [3, 3, 3],
  dialog: [4, 4, 5], modal: [4, 4, 5], drawer: [4, 4, 5], dropdown: [4, 4, 5], popover: [4, 4, 5],
  toast: [5, 5, 6], tooltip: [5, 5, 6], context_menu: [5, 5, 6]
});
const BEHTML_Z_HALF_TYPES = Object.freeze(["scrim", "shadow", "focus_ring", "resize_handle", "reveal_control", "ide_control", "drag_handle"]);
const BEHTML_MODAL_TYPES = Object.freeze(["dialog", "modal", "drawer"]);
const BEHTML_CHROME_TYPES = Object.freeze(["header", "sidebar", "toolbar", "footer", "hamburger_menu"]);
const BEHTML_SCRIM_TYPE = "scrim";
const BEHTML_KNOWN_CONTENT_KINDS = Object.freeze(["text", "url", "field_binding", "asset"]);
const BEHTML_KNOWN_ELEMENT_TYPES = new Set([...Object.keys(BEHTML_Z_TYPE_RULES), ...BEHTML_Z_HALF_TYPES]);

// rule id -> [code, default severity]
const BEHTML_Z_RULES = Object.freeze({
  invalid_depth: [E.E_BEHTML_Z_INVALID_DEPTH, SEVERITY_HARD], layer_collision: [E.E_BEHTML_Z_LAYER_COLLISION, SEVERITY_HARD],
  nesting_not_above: [E.W_BEHTML_Z_NESTING_NOT_ABOVE, SEVERITY_SOFT], semantic_mismatch: [E.W_BEHTML_Z_SEMANTIC_MISMATCH, SEVERITY_SOFT],
  skipped_layer: [E.W_BEHTML_Z_SKIPPED_LAYER, SEVERITY_SOFT], missing_scrim: [E.W_BEHTML_Z_MISSING_SCRIM, SEVERITY_SOFT],
  layer_crowded: [E.W_BEHTML_Z_LAYER_CROWDED, SEVERITY_SOFT], half_content_mismatch: [E.W_BEHTML_Z_HALF_CONTENT_MISMATCH, SEVERITY_SOFT],
  chrome_scrolls: [E.W_BEHTML_Z_CHROME_SCROLLS, SEVERITY_SOFT]
});

/** Same override keys and error behaviour as behtml_core_build_z_policy in Python. */
function behtml_core_build_z_policy(overrides = {}) {
  const unknown = Object.keys(overrides || {}).filter(k => !["severity", "crowd_limit", "max_layer", "type_rules", "half_types"].includes(k));
  if (unknown.length) throw new Error(`unknown Z policy keys: ${unknown.sort()}`);
  const policy = {
    severity: Object.fromEntries(Object.entries(BEHTML_Z_RULES).map(([id, [, sev]]) => [id, sev])),
    crowd_limit: 64, max_layer: BEHTML_Z_MAX_LAYER, type_rules: { ...BEHTML_Z_TYPE_RULES }, half_types: new Set(BEHTML_Z_HALF_TYPES),
    level(rule) { return this.severity[rule] || SEVERITY_OFF; }
  };
  for (const [id, sev] of Object.entries((overrides || {}).severity || {})) {
    if (!(id in BEHTML_Z_RULES)) throw new Error(`unknown Z rule id: ${JSON.stringify(id)}`);
    if (![SEVERITY_HARD, SEVERITY_SOFT, SEVERITY_OFF].includes(sev)) throw new Error(`severity for ${JSON.stringify(id)} must be hard|soft|off, got ${JSON.stringify(sev)}`);
    policy.severity[id] = sev;
  }
  if ("crowd_limit" in overrides) policy.crowd_limit = Math.trunc(Number(overrides.crowd_limit));
  if ("max_layer" in overrides) policy.max_layer = Math.trunc(Number(overrides.max_layer));
  for (const [t, triple] of Object.entries(overrides.type_rules || {})) policy.type_rules[t] = triple.map(v => Math.trunc(Number(v)));
  if ("half_types" in overrides) policy.half_types = new Set(overrides.half_types);
  return policy;
}
function behtml_core_default_layer(element_type, policy = behtml_core_build_z_policy()) { const r = policy.type_rules[element_type]; return r ? r[0] : 1; }

/** Field map by name from the document's own Fields (no positional literals). */
function behtml_core_get_field_map(doc) {
  // 105/105a rows are [record_uuid, ...Fields], so every field position shifts by one (same as the Python Core).
  const off = doc.Format_Version === "105" || doc.Format_Version === "105a" ? 1 : 0, m = {};
  if (off) m.record_uuid = 0;
  (doc.Fields || []).forEach((f, i) => { m[f.name] = i + off; });
  return m;
}
function behtml_core_row_to_dict(doc, row) { const m = behtml_core_get_field_map(doc), o = {}; for (const [n, i] of Object.entries(m)) o[n] = row[i]; return o; }

module.exports = {
  BEHTML_RY_PX, BEHTML_RZ_PX, BEHTML_RZ_HALF_PX, BEHTML_X_LANES, BEHTML_Z_MAX_LAYER, SEVERITY_HARD, SEVERITY_SOFT, SEVERITY_OFF,
  BEHTMLError, BEHTML_Z_LAYERS, BEHTML_Z_TYPE_RULES, BEHTML_Z_HALF_TYPES, BEHTML_MODAL_TYPES, BEHTML_CHROME_TYPES, BEHTML_SCRIM_TYPE,
  BEHTML_KNOWN_CONTENT_KINDS, BEHTML_KNOWN_ELEMENT_TYPES, BEHTML_Z_RULES,
  behtml_core_layer_name, behtml_core_z_validate, behtml_core_z_depth_px, behtml_core_z_from_depth_px, behtml_core_z_index, behtml_core_z_css,
  behtml_core_z_scrim_slot, behtml_core_validate_x_address, behtml_core_validate_y_start, behtml_core_y_span_to_px,
  behtml_core_build_z_policy, behtml_core_default_layer, behtml_core_get_field_map, behtml_core_row_to_dict
};
