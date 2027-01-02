/**
 * Library:         lib_bejson_BEHTML_core.ts
 * Family:          BEHTML
 * Module Purpose:  Z-axis constants and math, standard layer table, element-type layer rules and the hard/soft/off rule policy (TypeScript port, parity with Python and JS).
 * Architecture:    BEHTML on BEJSON 105 (TypeScript port of the JS/Python reference): one 105 table, one row per placed element, X0-X7 lanes, Ry=32px rows, Rz=32px layers; all field access by field name, never by position.
 * Version:         1.1.1
 * Release_Version: 350
 * Date:            2026-12-19
 * Author:          Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
 * Format_Creator:  Elton Boehnen
 * RELATIONAL_ID:   8db4a096-4172-46e4-95d9-4cbbe8fdd532
 */
import { BEHTML_ERRORS as E } from "./lib_bejson_BEHTML_bejson_errors";

const BEHTML_RY_PX = 32, BEHTML_RZ_PX = 32, BEHTML_RZ_HALF_PX = 16, BEHTML_X_LANES = 8, BEHTML_Z_MAX_LAYER = 31;
const BEHTML_MAX_ROWS = 4096, BEHTML_MAX_NESTING_DEPTH = 64, BEHTML_MAX_ELEMENTS = 20000, BEHTML_COLLISION_REPORT_CAP = 1000, BEHTML_MAX_LAYER_CEILING = 255, BEHTML_COLLISION_WORK_BUDGET = 20000000;
// Whitespace for field_binding / modifier tokens: the exact set Python str.strip and JS trim agree on.
const BEHTML_WS_CHARS = " \t\n\v\f\r\u00a0\u1680\u2000\u2001\u2002\u2003\u2004\u2005\u2006\u2007\u2008\u2009\u200a\u2028\u2029\u202f\u205f\u3000";
function behtml_core_strip(text: any) {
  const t = String(text); let a = 0, b = t.length;
  while (a < b && BEHTML_WS_CHARS.includes(t[a])) a++;
  while (b > a && BEHTML_WS_CHARS.includes(t[b - 1])) b--;
  return t.slice(a, b);
}
const SEVERITY_HARD = "hard", SEVERITY_SOFT = "soft", SEVERITY_OFF = "off";

export interface ZPolicy {
  severity: Record<string, string>; crowd_limit: number; max_layer: number; max_rows: number; max_nesting_depth: number;
  max_elements: number; max_collision_work: number; type_rules: Record<string, number[]>; half_types: Set<string>;
  level(rule: string): string;
}

export class BEHTMLError extends Error {
  code: number;
  detail: string;
  constructor(code: number, message: string) { super(`[E${code}] ${message}`); this.code = code; this.detail = message; }
}

const BEHTML_Z_LAYERS = Object.freeze([
  [0, "ground", "App/site background, canvas, wallpaper"], [1, "surface", "Cards, body sections, panels, tables, media"],
  [2, "control", "Buttons, inputs, tabs, toggles, links"], [3, "chrome", "Docked header, sidebar nav, toolbar, footer"],
  [4, "overlay", "Dialogs, drawers, dropdowns, popovers"], [5, "transient", "Toasts, tooltips, context menus, drag ghost"],
  [6, "system", "Reserved: system alerts, debug overlays"]
].map(([layer, name, description]) => Object.freeze({ layer, name, description })));

function behtml_core_layer_name(z: any) { const s = BEHTML_Z_LAYERS.find((l: any) => l.layer === z); return s ? s.name : `z${z}`; }

const _isInt = (v: any) => typeof v === "number" && Number.isInteger(v);
function behtml_core_z_validate(z_layer: any, z_half: any = false, max_layer: any = BEHTML_Z_MAX_LAYER) {
  if (!_isInt(z_layer) || z_layer < 0 || z_layer > max_layer)
    throw new BEHTMLError(E.E_BEHTML_Z_INVALID_DEPTH, `z_layer must be an integer 0-${max_layer}, got ${JSON.stringify(z_layer)}`);
  if (typeof z_half !== "boolean") throw new BEHTMLError(E.E_BEHTML_Z_INVALID_DEPTH, `z_half must be a boolean, got ${JSON.stringify(z_half)}`);
  return true;
}
function behtml_core_z_depth_px(z_layer: any, z_half: any = false) { behtml_core_z_validate(z_layer, z_half, 1e6); return z_layer * BEHTML_RZ_PX + (z_half ? BEHTML_RZ_HALF_PX : 0); }
function behtml_core_z_from_depth_px(depth: any) {
  if (!_isInt(depth) || depth < 0 || depth % BEHTML_RZ_HALF_PX) throw new BEHTMLError(E.E_BEHTML_Z_INVALID_DEPTH, `depth_px must be a non-negative multiple of 16, got ${JSON.stringify(depth)}`);
  return [Math.floor(depth / BEHTML_RZ_PX), depth % BEHTML_RZ_PX !== 0];
}
function behtml_core_z_index(z_layer: any, z_half: any = false) { return behtml_core_z_depth_px(z_layer, z_half); }
function behtml_core_z_css(z_layer: any, z_half: any = false, three_d: any = false) {
  const d = behtml_core_z_depth_px(z_layer, z_half);
  return `z-index:${d};` + (three_d ? `transform:translateZ(${d}px);` : "");
}
function behtml_core_z_scrim_slot(z_layer: any) {
  if (!_isInt(z_layer) || z_layer < 1) throw new BEHTMLError(E.E_BEHTML_Z_INVALID_DEPTH, `a scrim needs z_layer >= 1, got ${JSON.stringify(z_layer)}`);
  return [z_layer - 1, true];
}
function behtml_core_validate_x_address(x_start: any, x_span: any = 1) {
  if (!_isInt(x_start) || x_start < 0 || x_start >= BEHTML_X_LANES) throw new BEHTMLError(E.E_BEHTML_INVALID_X_ADDRESS, `x_start must be 0-${BEHTML_X_LANES - 1}, got ${JSON.stringify(x_start)}`);
  if (!_isInt(x_span) || x_span < 1) throw new BEHTMLError(E.E_BEHTML_X_SPAN_OVERFLOW, `x_span must be a positive integer, got ${JSON.stringify(x_span)}`);
  if (x_start + x_span > BEHTML_X_LANES) throw new BEHTMLError(E.E_BEHTML_X_SPAN_OVERFLOW, `x_start(${x_start}) + x_span(${x_span}) exceeds ${BEHTML_X_LANES} lanes`);
  return true;
}
function behtml_core_validate_y_start(y: any) { if (!_isInt(y) || y < 0) throw new BEHTMLError(E.E_BEHTML_INVALID_Y_INDEX, `y_start must be a non-negative integer, got ${JSON.stringify(y)}`); return true; }
function behtml_core_y_span_to_px(y_span: any) { if (!_isInt(y_span) || y_span < 1) throw new BEHTMLError(E.E_BEHTML_INVALID_Y_SPAN, `y_span must be a positive integer, got ${JSON.stringify(y_span)}`); return y_span * BEHTML_RY_PX; }

// element_type -> [default_layer, min_layer, max_layer]
const BEHTML_Z_TYPE_RULES: Readonly<Record<string, number[]>> = Object.freeze({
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
const BEHTML_Z_RULES: Readonly<Record<string, [number, string]>> = Object.freeze({
  invalid_depth: [E.E_BEHTML_Z_INVALID_DEPTH, SEVERITY_HARD], layer_collision: [E.E_BEHTML_Z_LAYER_COLLISION, SEVERITY_HARD],
  nesting_not_above: [E.W_BEHTML_Z_NESTING_NOT_ABOVE, SEVERITY_SOFT], semantic_mismatch: [E.W_BEHTML_Z_SEMANTIC_MISMATCH, SEVERITY_SOFT],
  skipped_layer: [E.W_BEHTML_Z_SKIPPED_LAYER, SEVERITY_SOFT], missing_scrim: [E.W_BEHTML_Z_MISSING_SCRIM, SEVERITY_SOFT],
  layer_crowded: [E.W_BEHTML_Z_LAYER_CROWDED, SEVERITY_SOFT], half_content_mismatch: [E.W_BEHTML_Z_HALF_CONTENT_MISMATCH, SEVERITY_SOFT],
  chrome_scrolls: [E.W_BEHTML_Z_CHROME_SCROLLS, SEVERITY_SOFT],
  absolute_collision: [E.E_BEHTML_Z_LAYER_COLLISION, SEVERITY_SOFT], containment: [E.E_BEHTML_INVALID_Y_SPAN, SEVERITY_SOFT],
  limits: [E.E_BEHTML_LIMIT_EXCEEDED, SEVERITY_HARD]
});

const _hasOwn = (o: any, k: any) => Object.prototype.hasOwnProperty.call(o, k);
const _isPlainObject = (v: any) => v !== null && typeof v === "object" && !Array.isArray(v);
function _policyInt(name: any, v: any, lo: any, hi: any) {
  if (typeof v !== "number" || !Number.isInteger(v) || v < lo || v > hi) throw new Error(`policy ${name} must be an integer ${lo}-${hi}, got ${JSON.stringify(v)}`);
  return v;
}

/** Same override keys, ranges and error behaviour as behtml_core_build_z_policy in Python (typos and bad types throw). */
function behtml_core_build_z_policy(overrides: any = {}): ZPolicy {
  if (!_isPlainObject(overrides)) throw new Error("policy overrides must be an object");
  const allowed = ["severity", "crowd_limit", "max_layer", "max_rows", "max_nesting_depth", "max_elements", "max_collision_work", "type_rules", "half_types"];
  const unknown = Object.keys(overrides).filter((k: any) => !allowed.includes(k));
  if (unknown.length) throw new Error(`unknown Z policy keys: ${unknown.sort()}`);
  const type_rules = Object.create(null);
  for (const [k, v] of Object.entries(BEHTML_Z_TYPE_RULES)) type_rules[k] = v;
  const policy: ZPolicy = {
    severity: Object.assign(Object.create(null), Object.fromEntries(Object.entries(BEHTML_Z_RULES).map(([id, [, sev]]) => [id, sev]))),
    crowd_limit: 64, max_layer: BEHTML_Z_MAX_LAYER, max_rows: BEHTML_MAX_ROWS, max_nesting_depth: BEHTML_MAX_NESTING_DEPTH,
    max_elements: BEHTML_MAX_ELEMENTS, max_collision_work: BEHTML_COLLISION_WORK_BUDGET, type_rules, half_types: new Set(BEHTML_Z_HALF_TYPES),
    level(rule: string): string { return _hasOwn(this.severity, rule) ? this.severity[rule] : SEVERITY_OFF; }
  };
  const sevOver = overrides.severity || {};
  if (!_isPlainObject(sevOver)) throw new Error("policy severity must be an object");
  for (const [id, sev] of Object.entries(sevOver as Record<string, any>)) {
    if (!_hasOwn(BEHTML_Z_RULES, id)) throw new Error(`unknown Z rule id: ${JSON.stringify(id)}`);
    if (![SEVERITY_HARD, SEVERITY_SOFT, SEVERITY_OFF].includes(sev)) throw new Error(`severity for ${JSON.stringify(id)} must be hard|soft|off, got ${JSON.stringify(sev)}`);
    policy.severity[id] = sev;
  }
  if ("crowd_limit" in overrides) policy.crowd_limit = _policyInt("crowd_limit", overrides.crowd_limit, 1, 1000000);
  if ("max_layer" in overrides) policy.max_layer = _policyInt("max_layer", overrides.max_layer, 0, BEHTML_MAX_LAYER_CEILING);
  if ("max_rows" in overrides) policy.max_rows = _policyInt("max_rows", overrides.max_rows, 1, 65535);
  if ("max_nesting_depth" in overrides) policy.max_nesting_depth = _policyInt("max_nesting_depth", overrides.max_nesting_depth, 1, 1024);
  if ("max_elements" in overrides) policy.max_elements = _policyInt("max_elements", overrides.max_elements, 1, 1000000);
  if ("max_collision_work" in overrides) policy.max_collision_work = _policyInt("max_collision_work", overrides.max_collision_work, 1000, 1000000000);
  const typeOver = overrides.type_rules || {};
  if (!_isPlainObject(typeOver)) throw new Error("policy type_rules must be an object");
  for (const [t, triple] of Object.entries(typeOver as Record<string, any>)) {
    if (!Array.isArray(triple) || triple.length !== 3) throw new Error(`type_rules[${JSON.stringify(t)}] must be [default, min, max]`);
    const [d, lo, hi] = triple.map((v: any) => _policyInt(`type_rules[${JSON.stringify(t)}]`, v, 0, BEHTML_MAX_LAYER_CEILING));
    if (lo > hi) throw new Error(`type_rules[${JSON.stringify(t)}] min ${lo} exceeds max ${hi}`);
    policy.type_rules[t] = [d, lo, hi];
  }
  if ("half_types" in overrides) {
    const h = overrides.half_types;
    if (!Array.isArray(h) || !h.every((t: any) => typeof t === "string")) throw new Error("policy half_types must be a list of strings (not a bare string)");
    policy.half_types = new Set(h);
  }
  return policy;
}

/** Preset for untrusted authors: UI-redress and layering rules hard, tight limits. Extra overrides merge on top. */
function behtml_core_untrusted_policy(overrides: any = {}) {
  const base = { severity: { absolute_collision: SEVERITY_HARD, containment: SEVERITY_HARD, nesting_not_above: SEVERITY_HARD, limits: SEVERITY_HARD },
                 max_elements: 5000, max_nesting_depth: 16, max_rows: 1024, max_collision_work: 5000000 };
  const merged = { ...base, ...Object.fromEntries(Object.entries(overrides).filter(([k]) => k !== "severity")) };
  merged.severity = { ...base.severity, ...(overrides.severity || {}) };
  return behtml_core_build_z_policy(merged);
}
function behtml_core_default_layer(element_type: string, policy: ZPolicy = behtml_core_build_z_policy()): number { const r = _hasOwn(policy.type_rules, element_type) ? policy.type_rules[element_type] : null; return r ? r[0] : 1; }

/** Field map by name from the document's own Fields (no positional literals). */
function behtml_core_get_field_map(doc: any) {
  // 105/105a rows are [record_uuid, ...Fields], so every field position shifts by one (same as the Python Core).
  const off = doc.Format_Version === "105" || doc.Format_Version === "105a" ? 1 : 0, m = Object.create(null);
  if (off) m.record_uuid = 0;
  (doc.Fields || []).forEach((f: any, i: any) => { m[f.name] = i + off; });
  return m;
}
function behtml_core_row_to_dict(doc: any, row: any) { const m = behtml_core_get_field_map(doc), o = Object.create(null); for (const [n, i] of Object.entries(m as Record<string, number>)) o[n] = row[i]; return o; }

export {
  BEHTML_RY_PX,
  BEHTML_RZ_PX,
  BEHTML_RZ_HALF_PX,
  BEHTML_X_LANES,
  BEHTML_Z_MAX_LAYER,
  BEHTML_MAX_ROWS,
  BEHTML_MAX_NESTING_DEPTH,
  BEHTML_MAX_ELEMENTS,
  BEHTML_COLLISION_REPORT_CAP,
  BEHTML_COLLISION_WORK_BUDGET,
  BEHTML_WS_CHARS,
  behtml_core_strip,
  SEVERITY_HARD,
  SEVERITY_SOFT,
  SEVERITY_OFF,
  BEHTML_Z_LAYERS,
  BEHTML_Z_TYPE_RULES,
  BEHTML_Z_HALF_TYPES,
  BEHTML_MODAL_TYPES,
  BEHTML_CHROME_TYPES,
  BEHTML_SCRIM_TYPE,
  BEHTML_KNOWN_CONTENT_KINDS,
  BEHTML_KNOWN_ELEMENT_TYPES,
  BEHTML_Z_RULES,
  behtml_core_layer_name,
  behtml_core_z_validate,
  behtml_core_z_depth_px,
  behtml_core_z_from_depth_px,
  behtml_core_z_index,
  behtml_core_z_css,
  behtml_core_z_scrim_slot,
  behtml_core_validate_x_address,
  behtml_core_validate_y_start,
  behtml_core_y_span_to_px,
  behtml_core_build_z_policy,
  behtml_core_untrusted_policy,
  behtml_core_default_layer,
  behtml_core_get_field_map,
  behtml_core_row_to_dict
};
