/**
 * Library:         lib_bejson_BEHTML_validator.ts
 * Family:          BEHTML
 * Module Purpose:  Anti-Drift Auditor (TypeScript port): structure, X/Y laws and the Z layer rules, each rule hard, soft or off per policy; identical findings to the Python reference.
 * Architecture:    BEHTML on BEJSON 105 (TypeScript port of the JS/Python reference): one 105 table, one row per placed element, X0-X7 lanes, Ry=32px rows, Rz=32px layers; all field access by field name, never by position.
 * Version:         1.1.1
 * Release_Version: 350
 * Date:            2026-12-19
 * Author:          Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
 * Format_Creator:  Elton Boehnen
 * RELATIONAL_ID:   885d66d9-59db-48fa-aea9-718ac54e3c15
 */
import { BEHTML_ERRORS as E, behtml_errors_name_of } from "./lib_bejson_BEHTML_bejson_errors";
import * as C from "./lib_bejson_BEHTML_core";

const STRUCTURE = "structure", FIELD_TYPE = "field_type", URL_TYPES = new Set(["link", "image", "media"]);
const DANGEROUS = /^(javascript|vbscript|data|file):/i;
const _hasOwn = (o: any, k: any) => Object.prototype.hasOwnProperty.call(o, k);

/** javascript:/vbscript:/data:/file:, a leading "//", or any backslash (browsers read "\" as "/"). */
function behtml_validator_is_dangerous_url(v: any) {
  const probe = String(v == null ? "" : v).replace(/[\x00-\x20]+/g, "");
  return probe.includes("\\") || probe.startsWith("//") || DANGEROUS.test(probe);
}
function _finding(code: any, rule: any, severity: any, element_id: any, message: any) { return { code, name: behtml_errors_name_of(code), rule, severity, element_id, message }; }
function _short(v: any, n: any = 60) { let t; try { t = JSON.stringify(v); } catch (_: any) { t = String(v); } if (t === undefined) t = String(v); return t.length <= n ? t : t.slice(0, n) + "..."; }
const _isInt = (v: any) => typeof v === "number" && Number.isInteger(v);

/** Container checks (the 105 Core validator is not re-run in JS; run it in Python or the JS Core when needed). */
function behtml_validator_validate_container(doc: any) {
  if (!doc || typeof doc !== "object" || Array.isArray(doc)) throw new C.BEHTMLError(E.E_BEHTML_NOT_BEJSON, "doc must be an object");
  if (!["105", "105a"].includes(doc.Format_Version)) throw new C.BEHTMLError(E.E_BEHTML_SCHEMA_MISMATCH, `Format_Version must be one of 105,105a, got ${_short(doc.Format_Version)}`);
  if (JSON.stringify(doc.Records_Type) !== JSON.stringify(["BEHTMLElement"])) throw new C.BEHTMLError(E.E_BEHTML_SCHEMA_MISMATCH, `Records_Type must be ["BEHTMLElement"]`);
  if (doc.Values !== undefined && !Array.isArray(doc.Values)) throw new C.BEHTMLError(E.E_BEHTML_SCHEMA_MISMATCH, "Values must be a list");
  if (!Array.isArray(doc.Fields) || !doc.Fields.length) throw new C.BEHTMLError(E.E_BEHTML_SCHEMA_MISMATCH, "Fields must be a non-empty list");
  const seen = new Set();
  for (const entry of doc.Fields) {
    const name = entry !== null && typeof entry === "object" && !Array.isArray(entry) ? entry.name : undefined;
    if (typeof name !== "string" || !name) throw new C.BEHTMLError(E.E_BEHTML_SCHEMA_MISMATCH, `every field needs a non-empty string name, got ${_short(entry)}`);
    if (seen.has(name)) throw new C.BEHTMLError(E.E_BEHTML_SCHEMA_MISMATCH, `duplicate field name ${_short(name)}: a hidden second column would make different readers see different values`);
    seen.add(name);
  }
}

function _fieldTypeProblems(el: any) {
  const bad = [];
  for (const n of ["element_type", "content_kind", "parent_id_fk", "content_ref", "bem_modifiers"]) if (el[n] !== null && el[n] !== undefined && typeof el[n] !== "string") bad.push(n);
  if (el.is_active !== null && el.is_active !== undefined && typeof el.is_active !== "boolean") bad.push("is_active");
  return bad;
}

/** items: [doc_index, y_top, y_bottom_exclusive, x_geometry]; returns [pairs [earlier, later], truncated]. `work` is a shared {budget, used, over} counter. */
function _sweepPairs(items: any, xOverlap: any, cap: any, work: any): [number[][], boolean] {
  const ordered = items.slice().sort((a: any, b: any) => (a[1] < b[1] ? -1 : a[1] > b[1] ? 1 : a[0] - b[0]));
  const pairs: number[][] = [];
  for (let i = 0; i < ordered.length; i++) {
    const a = ordered[i];
    for (let j = i + 1; j < ordered.length; j++) {
      const b = ordered[j];
      if (b[1] >= a[2]) break;
      if (work) { work.used += 1; if (work.used > work.budget) { work.over = true; return [pairs, true]; } }
      if (xOverlap(a[3], b[3])) {
        pairs.push([Math.min(a[0], b[0]), Math.max(a[0], b[0])]);
        if (pairs.length >= cap) return [pairs, true];
      }
    }
  }
  return [pairs, false];
}

function behtml_validator_audit_document(doc: any, { strict_types = false, policy = null }: { strict_types?: boolean; policy?: C.ZPolicy | null } = {}): any[] {
  try { return _audit(doc, strict_types, policy || C.behtml_core_build_z_policy()); }
  catch (e: any) {
    if (e instanceof C.BEHTMLError) throw e;
    throw new C.BEHTMLError(E.E_BEHTML_SCHEMA_MISMATCH, `validator could not process the document (${e && e.constructor ? e.constructor.name : "Error"})`);
  }
}

function _audit(doc: any, strict_types: any, policy: any) {
  if (!policy || typeof policy.level !== "function") throw new C.BEHTMLError(E.E_BEHTML_SCHEMA_MISMATCH, "policy must be built with behtml_core_build_z_policy() or behtml_core_untrusted_policy()");
  behtml_validator_validate_container(doc);
  const fieldMap = C.behtml_core_get_field_map(doc), positions = Object.entries(fieldMap as Record<string, number>);
  if (!positions.length) throw new C.BEHTMLError(E.E_BEHTML_SCHEMA_MISMATCH, "document has no Fields");
  const rowLen = Math.max(...positions.map(([, p]) => p)) + 1;
  const findings: any[] = [];
  const zAdd = (rule: string, id: any, msg: string, code: number | null = null) => { const lv = policy.level(rule); if (lv !== C.SEVERITY_OFF) findings.push(_finding(code !== null ? code : C.BEHTML_Z_RULES[rule][0], rule, lv, id, msg)); };

  const values = doc.Values || [];
  if (values.length > policy.max_elements) {
    if (policy.level("limits") === C.SEVERITY_HARD) throw new C.BEHTMLError(E.E_BEHTML_LIMIT_EXCEEDED, `${values.length} elements exceeds max_elements (${policy.max_elements})`);
    zAdd("limits", null, `${values.length} elements exceeds max_elements (${policy.max_elements})`);
  }

  const elements = new Map<string, any>(), ordered: any[] = [], indexOf = new Map<string, number>(), typedBad = new Set<string>(), goodXY = new Set<string>(), goodZ = new Set<string>();
  const depthOf = (el: any) => C.behtml_core_z_depth_px(el.z_layer, el.z_half);
  const parentOf = (el: any) => (typeof el.parent_id_fk === "string" ? el.parent_id_fk : null);

  // ---- Pass 1 ----
  for (const row of values) {
    if (!Array.isArray(row) || row.length !== rowLen) { findings.push(_finding(E.E_BEHTML_SCHEMA_MISMATCH, STRUCTURE, C.SEVERITY_HARD, null, `row must be a list of ${rowLen} cells, got ${_short(row)}`)); continue; }
    const el = Object.create(null); for (const [n, p] of positions) el[n] = row[p];
    const eid = el.element_id;
    if (eid === null || eid === undefined || eid === "") { findings.push(_finding(E.E_BEHTML_MISSING_ELEMENT_ID, STRUCTURE, C.SEVERITY_HARD, null, `record missing element_id: ${_short(el, 80)}`)); continue; }
    if (typeof eid !== "string") { findings.push(_finding(E.E_BEHTML_SCHEMA_MISMATCH, FIELD_TYPE, C.SEVERITY_HARD, null, `element_id must be a string, got ${_short(eid)}`)); continue; }
    if (elements.has(eid)) { findings.push(_finding(E.E_BEHTML_DUPLICATE_ELEMENT_ID, STRUCTURE, C.SEVERITY_HARD, eid, `duplicate element_id: ${_short(eid)}`)); continue; }
    elements.set(eid, el); indexOf.set(eid, ordered.length); ordered.push(el);

    const problems = _fieldTypeProblems(el);
    if (problems.length) { typedBad.add(eid); findings.push(_finding(E.E_BEHTML_SCHEMA_MISMATCH, FIELD_TYPE, C.SEVERITY_HARD, eid, `field(s) with the wrong type: ${problems.join(", ")}`)); continue; }

    const etype = el.element_type;
    if (!C.BEHTML_KNOWN_ELEMENT_TYPES.has(etype)) findings.push(_finding(E.E_BEHTML_INVALID_ELEMENT_TYPE, "element_type", strict_types ? C.SEVERITY_HARD : C.SEVERITY_SOFT, eid, `unrecognized element_type ${_short(etype)}`));
    try {
      C.behtml_core_validate_x_address(el.x_start, el.x_span); C.behtml_core_y_span_to_px(el.y_span); C.behtml_core_validate_y_start(el.y_start);
      let skip = false;
      if (el.y_start + el.y_span > policy.max_rows) {
        const lv = policy.level("limits");
        if (lv !== C.SEVERITY_OFF) findings.push(_finding(E.E_BEHTML_INVALID_Y_SPAN, "limits", lv, eid, `y_start + y_span (${el.y_start + el.y_span}) exceeds max_rows (${policy.max_rows})`));
        if (lv === C.SEVERITY_HARD) skip = true;
      }
      if (!skip) goodXY.add(eid);
    } catch (e: any) { if (!(e instanceof C.BEHTMLError)) throw e; findings.push(_finding(e.code, STRUCTURE, C.SEVERITY_HARD, eid, e.detail)); }
    try { C.behtml_core_z_validate(el.z_layer, el.z_half, policy.max_layer); goodZ.add(eid); }
    catch (e: any) { if (!(e instanceof C.BEHTMLError)) throw e; zAdd("invalid_depth", eid, e.detail); }

    const ckind = el.content_kind, cref = el.content_ref == null ? "" : el.content_ref;
    if (!C.BEHTML_KNOWN_CONTENT_KINDS.includes(ckind)) findings.push(_finding(E.E_BEHTML_INVALID_CONTENT_KIND, STRUCTURE, C.SEVERITY_HARD, eid, `content_kind ${_short(ckind)} not in ${C.BEHTML_KNOWN_CONTENT_KINDS}`));
    else if (ckind === "url" && !((cref.startsWith("https://") || cref.startsWith("http://") || cref.startsWith("/")) && !cref.startsWith("//") && !behtml_validator_is_dangerous_url(cref)))
      findings.push(_finding(E.E_BEHTML_INVALID_URL, STRUCTURE, C.SEVERITY_HARD, eid, `content_kind='url' requires http(s):// or a single-slash path with no backslash, got ${_short(cref)}`));
    else if (URL_TYPES.has(etype) && behtml_validator_is_dangerous_url(cref))
      findings.push(_finding(E.E_BEHTML_INVALID_URL, STRUCTURE, C.SEVERITY_HARD, eid, `'${etype}' content_ref uses a disallowed scheme or a backslash: ${_short(cref)}`));
    else if (ckind === "field_binding" && !C.behtml_core_strip(cref))
      findings.push(_finding(E.E_BEHTML_MISSING_FIELD_BINDING, STRUCTURE, C.SEVERITY_HARD, eid, "content_kind='field_binding' requires a non-empty content_ref"));
  }

  // ---- Pass 2: parents ----
  for (const el of ordered) { const p = parentOf(el); if (p !== null && !elements.has(p)) findings.push(_finding(E.E_BEHTML_PARENT_NOT_FOUND, STRUCTURE, C.SEVERITY_HARD, el.element_id, `parent_id_fk ${_short(p)} not found in document`)); }

  // ---- Pass 2b: cycles, O(n) ----
  const state = new Map(), cycleNodes = new Set();
  for (const el of ordered) {
    const start = el.element_id; if (state.has(start)) continue;
    const path = []; let cur = start;
    while (cur !== null && elements.has(cur) && !state.has(cur)) { state.set(cur, 1); path.push(cur); cur = parentOf(elements.get(cur)); }
    if (cur !== null && elements.has(cur) && state.get(cur) === 1) {
      let loop = path.slice(path.indexOf(cur));
      let first = loop[0]; for (const n of loop) if (indexOf.get(n)! < indexOf.get(first)!) first = n;
      const k = loop.indexOf(first); loop = loop.slice(k).concat(loop.slice(0, k));
      loop.forEach((n: any) => cycleNodes.add(n));
      findings.push(_finding(E.E_BEHTML_PARENT_CYCLE, STRUCTURE, C.SEVERITY_HARD, first, `parent_id_fk cycle: ${[...loop, loop[0]].join(" -> ")}`));
    }
    for (const n of path) state.set(n, 2);
  }

  // ---- Pass 2c: nesting depth ----
  const depth = new Map<string, any>();
  for (const el of ordered) {
    const chain = []; let cur = el.element_id, base;
    for (;;) {
      if (depth.has(cur)) { base = depth.get(cur); break; }
      if (cycleNodes.has(cur) || !elements.has(cur)) { base = null; break; }
      chain.push(cur);
      const nxt = parentOf(elements.get(cur));
      if (nxt === null) { base = -1; break; }
      cur = nxt;
    }
    for (let i = chain.length - 1; i >= 0; i--) { if (base === null) depth.set(chain[i], null); else { base += 1; depth.set(chain[i], base); } }
  }
  const tooDeep = ordered.filter((el: any) => (depth.get(el.element_id) || 0) > policy.max_nesting_depth).map((el: any) => el.element_id);
  if (tooDeep.length) zAdd("limits", tooDeep[0], `nesting depth ${depth.get(tooDeep[0])} exceeds max_nesting_depth (${policy.max_nesting_depth}); ${tooDeep.length} element(s) too deep`);

  // ---- Pass 3: Z rules ----
  const gkey = (scope: any, d: any) => JSON.stringify([scope, d]);
  const scrims = new Set(), groups = new Map();
  for (const el of ordered) if (goodZ.has(el.element_id) && !typedBad.has(el.element_id)) {
    const d = depthOf(el), k = gkey(parentOf(el), d);
    if (!groups.has(k)) groups.set(k, { scope: parentOf(el), depth: d, members: [] });
    groups.get(k).members.push(el);
    if (el.element_type === C.BEHTML_SCRIM_TYPE) scrims.add(k);
  }
  for (const el of ordered) {
    const eid = el.element_id; if (!goodZ.has(eid) || typedBad.has(eid)) continue;
    const etype = el.element_type, layer = el.z_layer, half = el.z_half, d = depthOf(el);
    if (half) { if (!policy.half_types.has(etype)) zAdd("half_content_mismatch", eid, `${_short(etype)} sits on half-layer ${d}px; half-layers hold attachments (${[...policy.half_types].sort().join(", ")})`); }
    else {
      if (policy.half_types.has(etype)) zAdd("semantic_mismatch", eid, `attachment ${_short(etype)} sits on full layer z${layer}; use a half-layer`);
      const r = _hasOwn(policy.type_rules, etype) ? policy.type_rules[etype] : null;
      if (r && !(r[1] <= layer && layer <= r[2])) zAdd("semantic_mismatch", eid, `${_short(etype)} is on z${layer} (${C.behtml_core_layer_name(layer)}); allowed z${r[1]}-z${r[2]}`);
    }
    const pid = parentOf(el), parent = pid ? elements.get(pid) : undefined;
    if (parent && goodZ.has(parent.element_id) && !typedBad.has(parent.element_id)) {
      const gap = d - depthOf(parent);
      if (gap <= 0) zAdd("nesting_not_above", eid, `depth ${d}px is not above container ${_short(parent.element_id)} (${depthOf(parent)}px)`);
      else if (!half && gap > C.BEHTML_RZ_PX) zAdd("skipped_layer", eid, `${gap}px above container ${_short(parent.element_id)} skips ${Math.floor(gap / C.BEHTML_RZ_PX) - 1} layer(s)`);
    }
    if (C.BEHTML_MODAL_TYPES.includes(etype) && !half && layer >= 1 && !scrims.has(gkey(pid, d - C.BEHTML_RZ_HALF_PX)))
      zAdd("missing_scrim", eid, `${_short(etype)} at ${d}px has no scrim at ${d - C.BEHTML_RZ_HALF_PX}px`);
    if (C.BEHTML_CHROME_TYPES.includes(etype) && String(el.bem_modifiers || "").split(",").map((t: any) => C.behtml_core_strip(t)).includes("scroll")) zAdd("chrome_scrolls", eid, `docked chrome ${_short(etype)} carries the 'scroll' modifier`);
  }
  for (const g of groups.values()) if (g.members.length > policy.crowd_limit) zAdd("layer_crowded", null, `${g.members.length} elements at ${g.depth}px in scope ${_short(g.scope)} (limit ${policy.crowd_limit})`);

  // ---- Pass 4: collisions (sweep) ----
  const cap = C.BEHTML_COLLISION_REPORT_CAP;
  const work = policy.level("limits") !== C.SEVERITY_OFF ? { budget: policy.max_collision_work, used: 0, over: false } : null;
  const emitPairs = (rule: any, pairs: any, truncated: any, describe: any) => {
    pairs.slice().sort((p: any, q: any) => (p[1] - q[1]) || (p[0] - q[0])).forEach(([f, l]: any) => zAdd(rule, ordered[l].element_id, describe(ordered[f], ordered[l])));
    if (truncated && !(work && work.over)) zAdd(rule, null, `collision report truncated after ${cap} pairs`);
  };
  if (policy.level("layer_collision") !== C.SEVERITY_OFF) {
    const all = []; let anyTrunc = false;
    for (const g of groups.values()) {
      const items = g.members.filter((m: any) => goodXY.has(m.element_id)).map((m: any) => [indexOf.get(m.element_id), m.y_start, m.y_start + m.y_span, [m.x_start, m.x_start + m.x_span]]);
      if (items.length < 2) continue;
      const [pairs, trunc] = _sweepPairs(items, (p: any, q: any) => p[0] < q[1] && q[0] < p[1], cap - all.length, work);
      for (const p of pairs) all.push(p);
      if (trunc || all.length >= cap) { anyTrunc = true; break; }
    }
    emitPairs("layer_collision", all, anyTrunc, (a: any, b: any) => `overlaps ${_short(a.element_id)} on the same layer (${depthOf(a)}px) at x=${Math.max(a.x_start, b.x_start)}, y=${Math.max(a.y_start, b.y_start)}`);
  }
  const wantAbs = policy.level("absolute_collision") !== C.SEVERITY_OFF, wantContain = policy.level("containment") !== C.SEVERITY_OFF;
  if (wantAbs || wantContain) {
    const geom = new Map(), LANES = BigInt(C.BEHTML_X_LANES);
    const resolvable = ordered.filter((e: any) => depth.get(e.element_id) != null && goodXY.has(e.element_id))
      .sort((a: any, b: any) => (depth.get(a.element_id) - depth.get(b.element_id)) || (indexOf.get(a.element_id)! - indexOf.get(b.element_id)!));
    for (const el of resolvable) {
      const eid = el.element_id, pid = parentOf(el);
      if (pid === null) geom.set(eid, [BigInt(el.x_start), BigInt(el.x_span), LANES, el.y_start, el.y_span]);
      else if (geom.has(pid)) {
        const [pln, pwn, pden, ptop, prows] = geom.get(pid);
        geom.set(eid, [LANES * pln + BigInt(el.x_start) * pwn, BigInt(el.x_span) * pwn, LANES * pden, ptop + el.y_start, el.y_span]);
        if (wantContain && el.y_start + el.y_span > prows) zAdd("containment", eid, `rows ${el.y_start}-${el.y_start + el.y_span} overflow container ${_short(pid)} (${prows} rows)`);
      }
    }
    if (wantAbs) {
      const byDepth = new Map();
      for (const el of ordered) {
        const eid = el.element_id;
        if (geom.has(eid) && goodZ.has(eid) && !typedBad.has(eid)) {
          const [ln, wn, den, top, rows] = geom.get(eid), d = depthOf(el);
          if (!byDepth.has(d)) byDepth.set(d, []);
          byDepth.get(d).push([indexOf.get(eid), top, top + rows, [ln, wn, den, parentOf(el)]]);
        }
      }
      const absX = (p: any, q: any) => p[3] === q[3] ? false : (p[0] * q[2] < (q[0] + q[1]) * p[2] && q[0] * p[2] < (p[0] + p[1]) * q[2]);
      const all = []; let trunc = false;
      for (const d of [...byDepth.keys()].sort((a: any, b: any) => a - b)) {
        const [pairs, t] = _sweepPairs(byDepth.get(d), absX, cap - all.length, work);
        for (const p of pairs) all.push(p);
        if (t || all.length >= cap) { trunc = true; break; }
      }
      emitPairs("absolute_collision", all, trunc, (a: any) => `renders over ${_short(a.element_id)} at the same depth (${depthOf(a)}px) in a different scope`);
    }
  }
  if (work && work.over) zAdd("limits", null, `collision analysis stopped after ${policy.max_collision_work} comparisons (max_collision_work): the document is too complex to verify; reduce overlapping same-depth boxes or raise the limit`);
  return findings;
}

function behtml_validator_validate_document(doc: any, opts: any = {}) {
  const findings = behtml_validator_audit_document(doc, opts);
  const hard = findings.find((f: any) => f.severity === C.SEVERITY_HARD);
  if (hard) throw new C.BEHTMLError(hard.code, hard.message);
  return findings;
}
function behtml_validator_format_report(findings: any) {
  const hard = findings.filter((f: any) => f.severity === C.SEVERITY_HARD).length, soft = findings.filter((f: any) => f.severity === C.SEVERITY_SOFT).length;
  const lines = findings.map((f: any) => `${f.severity.toUpperCase()} ${f.name}(${f.code})${f.element_id ? ` [${f.element_id}]` : ""}: ${f.message}`);
  return [...(lines.length ? lines : ["clean"]), `-- ${hard} hard, ${soft} soft`].join("\n");
}

export {
  behtml_validator_validate_container,
  behtml_validator_audit_document,
  behtml_validator_validate_document,
  behtml_validator_format_report,
  behtml_validator_is_dangerous_url
};
