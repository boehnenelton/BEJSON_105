/**
 * Library:         lib_bejson_BEHTML_validator.js
 * Family:          BEHTML
 * Module Purpose:  Anti-Drift Auditor (JS parity port): structure, X/Y laws and the Z layer rules, each rule hard, soft or off per policy.
 * Architecture:    BEHTML on BEJSON 105: one 105 table, one row per placed element, X0-X7 lanes, Ry=32px rows, Rz=32px layers; all field access by field name (field map), never by position.
 * Version:         1.0.1
 * Release_Version: 311
 * Date:            2026-12-07
 * Author:          Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
 * Format_Creator:  Elton Boehnen
 * RELATIONAL_ID:   5afdbc1d-e4f4-4b7d-9328-f96bf700ecff
 */
"use strict";

const { BEHTML_ERRORS: E, behtml_errors_name_of } = require("./lib_bejson_BEHTML_bejson_errors.js");
const C = require("./lib_bejson_BEHTML_core.js");

const STRUCTURE = "structure", URL_TYPES = new Set(["link", "image", "media"]);
const DANGEROUS = /^(javascript|vbscript|data|file):/i;

function behtml_validator_is_dangerous_url(v) { return DANGEROUS.test(String(v == null ? "" : v).replace(/[\x00-\x20]+/g, "")); }
function _finding(code, rule, severity, element_id, message) { return { code, name: behtml_errors_name_of(code), rule, severity, element_id, message }; }

/** Container checks (the 105 Core validator is not re-run in JS; run it in Python or the JS Core when needed). */
function behtml_validator_validate_container(doc) {
  if (!doc || typeof doc !== "object" || Array.isArray(doc)) throw new C.BEHTMLError(E.E_BEHTML_NOT_BEJSON, "doc must be an object");
  if (!["105", "105a"].includes(doc.Format_Version)) throw new C.BEHTMLError(E.E_BEHTML_SCHEMA_MISMATCH, `Format_Version must be one of 105,105a, got ${JSON.stringify(doc.Format_Version)}`);
  if (JSON.stringify(doc.Records_Type) !== JSON.stringify(["BEHTMLElement"])) throw new C.BEHTMLError(E.E_BEHTML_SCHEMA_MISMATCH, `Records_Type must be ["BEHTMLElement"]`);
}

function behtml_validator_audit_document(doc, { strict_types = false, policy = null } = {}) {
  policy = policy || C.behtml_core_build_z_policy();
  behtml_validator_validate_container(doc);
  if (!Object.keys(C.behtml_core_get_field_map(doc)).length) throw new C.BEHTMLError(E.E_BEHTML_SCHEMA_MISMATCH, "document has no Fields");
  const findings = [], elements = new Map(), ordered = [], goodXY = new Set(), goodZ = new Set();
  const zAdd = (rule, id, msg) => { const lv = policy.level(rule); if (lv !== C.SEVERITY_OFF) findings.push(_finding(C.BEHTML_Z_RULES[rule][0], rule, lv, id, msg)); };
  const depthOf = el => C.behtml_core_z_depth_px(el.z_layer, el.z_half);
  const asInt = v => v;

  for (const row of doc.Values || []) {
    const el = C.behtml_core_row_to_dict(doc, row), eid = el.element_id;
    if (!eid) { findings.push(_finding(E.E_BEHTML_MISSING_ELEMENT_ID, STRUCTURE, C.SEVERITY_HARD, null, "record missing element_id")); continue; }
    if (elements.has(eid)) { findings.push(_finding(E.E_BEHTML_DUPLICATE_ELEMENT_ID, STRUCTURE, C.SEVERITY_HARD, eid, `duplicate element_id: ${eid}`)); continue; }
    elements.set(eid, el); ordered.push(el);
    if (!C.BEHTML_KNOWN_ELEMENT_TYPES.has(el.element_type))
      findings.push(_finding(E.E_BEHTML_INVALID_ELEMENT_TYPE, "element_type", strict_types ? C.SEVERITY_HARD : C.SEVERITY_SOFT, eid, `unrecognized element_type '${el.element_type}'`));
    try { C.behtml_core_validate_x_address(asInt(el.x_start), asInt(el.x_span)); C.behtml_core_y_span_to_px(el.y_span); C.behtml_core_validate_y_start(el.y_start); goodXY.add(eid); }
    catch (e) { if (!(e instanceof C.BEHTMLError)) throw e; findings.push(_finding(e.code, STRUCTURE, C.SEVERITY_HARD, eid, e.detail)); }
    try { C.behtml_core_z_validate(el.z_layer, el.z_half, policy.max_layer); goodZ.add(eid); }
    catch (e) { if (!(e instanceof C.BEHTMLError)) throw e; zAdd("invalid_depth", eid, e.detail); }

    const ckind = el.content_kind, cref = el.content_ref == null ? "" : String(el.content_ref);
    if (!C.BEHTML_KNOWN_CONTENT_KINDS.includes(ckind)) findings.push(_finding(E.E_BEHTML_INVALID_CONTENT_KIND, STRUCTURE, C.SEVERITY_HARD, eid, `content_kind '${ckind}' not in ${C.BEHTML_KNOWN_CONTENT_KINDS}`));
    else if (ckind === "url" && !((cref.startsWith("https://") || cref.startsWith("http://") || cref.startsWith("/")) && !cref.toLowerCase().startsWith("javascript:")))
      findings.push(_finding(E.E_BEHTML_INVALID_URL, STRUCTURE, C.SEVERITY_HARD, eid, `content_kind='url' requires http(s):// or / path, got '${cref}'`));
    else if (URL_TYPES.has(el.element_type) && behtml_validator_is_dangerous_url(cref))
      findings.push(_finding(E.E_BEHTML_INVALID_URL, STRUCTURE, C.SEVERITY_HARD, eid, `'${el.element_type}' content_ref uses a disallowed URL scheme: '${cref}'`));
    else if (ckind === "field_binding" && !cref.trim())
      findings.push(_finding(E.E_BEHTML_MISSING_FIELD_BINDING, STRUCTURE, C.SEVERITY_HARD, eid, "content_kind='field_binding' requires a non-empty content_ref"));
  }

  for (const el of ordered) { const p = el.parent_id_fk; if (p != null && !elements.has(p)) findings.push(_finding(E.E_BEHTML_PARENT_NOT_FOUND, STRUCTURE, C.SEVERITY_HARD, el.element_id, `parent_id_fk '${p}' not found in document`)); }

  const cycReported = new Set();
  for (const el of ordered) {
    const seen = []; let cur = el.element_id;
    while (cur != null && elements.has(cur) && !seen.includes(cur)) { seen.push(cur); cur = elements.get(cur).parent_id_fk == null ? null : elements.get(cur).parent_id_fk; }
    if (cur != null && seen.includes(cur) && seen.slice(seen.indexOf(cur)).includes(el.element_id) && !cycReported.has(el.element_id)) {
      const loop = seen.slice(seen.indexOf(cur)); loop.forEach(i => cycReported.add(i));
      findings.push(_finding(E.E_BEHTML_PARENT_CYCLE, STRUCTURE, C.SEVERITY_HARD, el.element_id, `parent_id_fk cycle: ${[...loop, loop[0]].join(" -> ")}`));
    }
  }

  const key = (scope, d) => `${scope === null || scope === undefined ? "\u0000" : scope}|${d}`;
  const scrims = new Set(), groups = new Map();
  for (const el of ordered) if (goodZ.has(el.element_id)) {
    const d = depthOf(el), k = key(el.parent_id_fk, d);
    if (!groups.has(k)) groups.set(k, { scope: el.parent_id_fk, depth: d, ids: [] });
    groups.get(k).ids.push(el.element_id);
    if (el.element_type === C.BEHTML_SCRIM_TYPE) scrims.add(k);
  }
  for (const el of ordered) {
    const eid = el.element_id; if (!goodZ.has(eid)) continue;
    const etype = el.element_type, layer = el.z_layer, half = el.z_half, depth = depthOf(el);
    if (half) { if (!policy.half_types.has(etype)) zAdd("half_content_mismatch", eid, `'${etype}' sits on half-layer ${depth}px; half-layers hold attachments (${[...policy.half_types].sort().join(", ")})`); }
    else {
      if (policy.half_types.has(etype)) zAdd("semantic_mismatch", eid, `attachment '${etype}' sits on full layer z${layer}; use a half-layer`);
      const r = policy.type_rules[etype];
      if (r && !(r[1] <= layer && layer <= r[2])) zAdd("semantic_mismatch", eid, `'${etype}' is on z${layer} (${C.behtml_core_layer_name(layer)}); allowed z${r[1]}-z${r[2]}`);
    }
    const parent = el.parent_id_fk ? elements.get(el.parent_id_fk) : undefined;
    if (parent && goodZ.has(parent.element_id)) {
      const gap = depth - depthOf(parent);
      if (gap <= 0) zAdd("nesting_not_above", eid, `depth ${depth}px is not above container '${parent.element_id}' (${depthOf(parent)}px)`);
      else if (!half && gap > C.BEHTML_RZ_PX) zAdd("skipped_layer", eid, `${gap}px above container '${parent.element_id}' skips ${Math.floor(gap / C.BEHTML_RZ_PX) - 1} layer(s)`);
    }
    if (C.BEHTML_MODAL_TYPES.includes(etype) && !half && layer >= 1 && !scrims.has(key(el.parent_id_fk, depth - C.BEHTML_RZ_HALF_PX)))
      zAdd("missing_scrim", eid, `'${etype}' at ${depth}px has no scrim at ${depth - C.BEHTML_RZ_HALF_PX}px`);
    if (C.BEHTML_CHROME_TYPES.includes(etype) && String(el.bem_modifiers || "").split(",").map(t => t.trim()).includes("scroll"))
      zAdd("chrome_scrolls", eid, `docked chrome '${etype}' carries the 'scroll' modifier`);
  }
  for (const g of groups.values()) if (g.ids.length > policy.crowd_limit) zAdd("layer_crowded", null, `${g.ids.length} elements at ${g.depth}px in scope ${JSON.stringify(g.scope)} (limit ${policy.crowd_limit})`);

  if (policy.level("layer_collision") !== C.SEVERITY_OFF) {
    const owners = new Map(), reported = new Set();
    for (const el of ordered) {
      const eid = el.element_id; if (!goodZ.has(eid) || !goodXY.has(eid)) continue;
      const d = depthOf(el);
      for (let dx = 0; dx < el.x_span; dx++) for (let dy = 0; dy < el.y_span; dy++) {
        const k = `${key(el.parent_id_fk, d)}|${el.x_start + dx}|${el.y_start + dy}`, other = owners.has(k) ? owners.get(k) : (owners.set(k, eid), eid);
        if (other !== eid) { const pair = [other, eid].sort().join("\u0001"); if (!reported.has(pair)) { reported.add(pair); zAdd("layer_collision", eid, `overlaps '${other}' on the same layer (${d}px) at x=${el.x_start + dx}, y=${el.y_start + dy}`); } }
      }
    }
  }
  return findings;
}

function behtml_validator_validate_document(doc, opts = {}) {
  const findings = behtml_validator_audit_document(doc, opts);
  const hard = findings.find(f => f.severity === C.SEVERITY_HARD);
  if (hard) throw new C.BEHTMLError(hard.code, hard.message);
  return findings;
}
function behtml_validator_format_report(findings) {
  const hard = findings.filter(f => f.severity === C.SEVERITY_HARD).length, soft = findings.filter(f => f.severity === C.SEVERITY_SOFT).length;
  const lines = findings.map(f => `${f.severity.toUpperCase()} ${f.name}(${f.code})${f.element_id ? ` [${f.element_id}]` : ""}: ${f.message}`);
  return [...(lines.length ? lines : ["clean"]), `-- ${hard} hard, ${soft} soft`].join("\n");
}
module.exports = { behtml_validator_validate_container, behtml_validator_audit_document, behtml_validator_validate_document, behtml_validator_format_report, behtml_validator_is_dangerous_url };
