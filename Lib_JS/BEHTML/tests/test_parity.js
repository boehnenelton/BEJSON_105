/**
 * Library:         test_parity.js
 * Family:          BEHTML
 * Module Purpose:  Replay the Python-generated fixtures through the JS validator and require identical findings (code, rule, severity, element) and identical hard-error behaviour.
 * Architecture:    BEHTML on BEJSON 105; Node built-in test runner, no dependencies.
 * Version:         1.1.1
 * Release_Version: 320
 * Date:            2026-12-18
 * Author:          Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
 * Format_Creator:  Elton Boehnen
 * RELATIONAL_ID:   08fb506b-ef99-45da-ac83-400744471247
 */
"use strict";
const test = require("node:test"), assert = require("node:assert/strict"), path = require("node:path"), fs = require("node:fs");
const V = require("../lib_bejson_BEHTML_validator.js"), C = require("../lib_bejson_BEHTML_core.js");
const cases = JSON.parse(fs.readFileSync(path.join(__dirname, "parity_fixtures.json"), "utf8"));

for (const c of cases) {
  test(`parity: ${c.doc_name} / ${c.policy_name} / strict=${c.strict_types}`, () => {
    if (c.expected && c.expected.policy_error) {          // policy-validation parity
      if (c.expected.policy_error === "raises") assert.throws(() => C.behtml_core_build_z_policy(c.policy));
      else assert.doesNotThrow(() => C.behtml_core_build_z_policy(c.policy));
      return;
    }
    const policy = C.behtml_core_build_z_policy(c.policy);
    const run = () => V.behtml_validator_audit_document(c.doc, { strict_types: c.strict_types, policy });
    if (c.expected && c.expected.raises !== undefined) { assert.throws(run, e => e.code === c.expected.raises); return; }
    assert.deepEqual(run().map(f => [f.code, f.rule, f.severity, f.element_id]), c.expected);
  });
}
test("z math", () => {
  assert.equal(C.behtml_core_z_depth_px(4), 128);
  assert.equal(C.behtml_core_z_depth_px(3, true), 112);
  assert.deepEqual(C.behtml_core_z_from_depth_px(48), [1, true]);
  assert.equal(C.behtml_core_z_css(2), "z-index:64;");
  assert.throws(() => C.behtml_core_z_from_depth_px(17), e => e.code === 319);
  assert.throws(() => C.behtml_core_z_validate(true, false), e => e.code === 319);
  assert.deepEqual(C.behtml_core_z_scrim_slot(4), [3, true]);
});
test("policy typos rejected", () => {
  for (const bad of [{ severity: { nonsense: "soft" } }, { severity: { skipped_layer: "maybe" } }, { bogus: 1 }]) assert.throws(() => C.behtml_core_build_z_policy(bad));
});
test("validate_document raises first hard finding", () => {
  const d = cases.find(c => c.doc_name === "collisions" && c.policy_name === "default" && !c.strict_types).doc;
  assert.throws(() => V.behtml_validator_validate_document(d), e => e.code === 320);
});

// ---- red-team regressions (2026-12-12) ----
const FIELDS = ["element_id", "element_type", "y_start", "y_span", "x_start", "x_span", "z_layer", "z_half", "bem_modifiers", "content_ref", "parent_id_fk", "is_active", "content_kind"];
const mkdoc = rows => ({ Format: "BEJSON", Format_Version: "105", Records_Type: ["BEHTMLElement"], Fields: FIELDS.map(name => ({ name })), Values: rows });
const mkrow = (o) => ["u-" + o.id, o.id, o.t || "card", o.y ?? 0, o.ys ?? 1, o.x ?? 0, o.xs ?? 1, o.z ?? 1, o.h ?? false, null, o.ref ?? null, o.p ?? null, false, "text"];
const timed = f => { const t = Date.now(); const r = f(); return [r, (Date.now() - t) / 1000]; };

test("RT-01 huge y_span: hard finding, no cell loop", () => {
  const [f, secs] = timed(() => V.behtml_validator_audit_document(mkdoc([mkrow({ id: "big", ys: 1e13, xs: 8 })])));
  assert.ok(secs < 1, `took ${secs}s`);
  assert.ok(f.some(x => x.code === 307 && x.severity === "hard"));
  const off = C.behtml_core_build_z_policy({ severity: { limits: "off" } });
  const [, s2] = timed(() => V.behtml_validator_audit_document(mkdoc([mkrow({ id: "big", ys: 3e6, xs: 8 })]), { policy: off }));
  assert.ok(s2 < 1, `sweep took ${s2}s`);
});
test("RT-02/03 deep chain and long cycle are linear", () => {
  const rows = [mkrow({ id: "e0" })];
  for (let i = 1; i < 3000; i++) rows.push(mkrow({ id: "e" + i, t: "panel", p: "e" + (i - 1), z: Math.min(i + 1, 31) }));
  const [f, secs] = timed(() => V.behtml_validator_audit_document(mkdoc(rows)));
  assert.ok(secs < 3, `chain took ${secs}s`);
  assert.ok(f.some(x => x.code === 329 && x.severity === "hard"));
  const n = 5000, cyc = []; for (let i = 0; i < n; i++) cyc.push(mkrow({ id: "c" + i, p: "c" + ((i + 1) % n) }));
  const pol = C.behtml_core_build_z_policy({ max_elements: 100000, severity: { limits: "off" } });
  const [g, s3] = timed(() => V.behtml_validator_audit_document(mkdoc(cyc), { policy: pol }));
  assert.ok(s3 < 3, `cycle took ${s3}s`);
  assert.equal(g.filter(x => x.code === 328).length, 1);
});
test("RT-04 hostile types become hard findings, never silent passes", () => {
  for (const id of [["x"], { a: 1 }, 5, true]) {
    const r = mkrow({ id: "a" }); r[1] = id;
    const f = V.behtml_validator_audit_document(mkdoc([r]));
    assert.ok(f.some(x => x.code === 301 && x.severity === "hard"), JSON.stringify(id));
  }
});
test("RT-05 backslash and protocol-relative URLs rejected", () => {
  for (const ref of ["/\\evil.example", "\\\\evil.example", "//evil.example", "javascript:alert(1)"]) {
    assert.throws(() => V.behtml_validator_validate_document(mkdoc([mkrow({ id: "l", t: "link", z: 2, ref })])), e => e.code === 315, ref);
  }
  assert.deepEqual(V.behtml_validator_audit_document(mkdoc([mkrow({ id: "l", t: "link", z: 2, ref: "/docs/a" })])), []);
});
test("RT-06 prototype-named types and policy keys", () => {
  for (const t of ["constructor", "__proto__", "toString", "hasOwnProperty", "valueOf"])
    assert.deepEqual(V.behtml_validator_audit_document(mkdoc([mkrow({ id: "a", t })])).map(f => f.rule), ["element_type"]);
  for (const k of ["constructor", "toString", "__proto__"]) assert.throws(() => C.behtml_core_build_z_policy({ severity: { [k]: "soft" } }));
});
test("untrusted preset", () => {
  const p = C.behtml_core_untrusted_policy({ max_elements: 10 });
  assert.deepEqual([p.max_elements, p.max_nesting_depth, p.max_rows, p.level("absolute_collision")], [10, 16, 1024, "hard"]);
});

// ---- red-team round 2 regressions (2026-12-18, BEHTML 1.1.1) ----
function tree(levels) {
  const rows = [], cur0 = [];
  for (let i = 0; i < 8; i++) { rows.push(mkrow({ id: "L0_" + i, t: "card", ys: 1000, x: i, z: 1 })); cur0.push("L0_" + i); }
  let cur = cur0;
  for (let l = 1; l < levels; l++) { const nxt = []; for (const p of cur) for (let k = 0; k < 8; k++) { const id = `L${l}_${p}_${k}`; rows.push(mkrow({ id, t: l === levels - 1 ? "button" : "panel", ys: l === levels - 1 ? 900 : 1000, x: k, z: Math.min(l + 1, 5), p })); nxt.push(id); } cur = nxt; }
  return mkdoc(rows);
}
const quiet = (extra, sev = {}) => C.behtml_core_build_z_policy({ severity: { nesting_not_above: "off", skipped_layer: "off", semantic_mismatch: "off", layer_crowded: "off", ...sev }, ...extra });

test("RT2-01 collision work budget: bounded time, hard finding", () => {
  const [f, secs] = timed(() => V.behtml_validator_audit_document(tree(5), { policy: quiet({ max_elements: 100000 }) }));
  assert.ok(secs < 10, `took ${secs}s`);
  assert.equal(f.filter(x => x.rule === "limits" && x.code === 329 && x.severity === "hard").length, 1);
  const small = tree(3);
  assert.equal(V.behtml_validator_audit_document(small, { policy: quiet({}) }).filter(x => x.severity === "hard").length, 0);
  assert.equal(V.behtml_validator_audit_document(small, { policy: quiet({ max_collision_work: 1000 }) }).filter(x => x.rule === "limits").length, 1);
  assert.equal(V.behtml_validator_audit_document(small, { policy: quiet({ max_collision_work: 1000 }, { limits: "off" }) }).filter(x => x.rule === "limits").length, 0);
});
test("RT2-02 JSON 2 and 2.0 are the same number", () => {
  const r = mkrow({ id: "a", xs: 2 }); r[5] = 2.0;
  assert.deepEqual(V.behtml_validator_audit_document(mkdoc([r])), []);
  assert.equal(C.behtml_core_build_z_policy({ crowd_limit: 10.0 }).crowd_limit, 10);
  assert.throws(() => C.behtml_core_build_z_policy({ crowd_limit: 10.5 }));
});
test("RT2-03 whitespace set matches Python exactly", () => {
  const bind = ref => { const r = mkrow({ id: "a", t: "label", ref }); r[13] = "field_binding"; return V.behtml_validator_audit_document(mkdoc([r])).map(f => f.code); };
  for (const [ref, empty] of [["\ufeff", false], ["\x1f", false], ["\x85", false], ["\u00a0", true], [" \t\n", true], ["\u3000", true], ["\u2028", true], ["x", false]])
    assert.deepEqual(bind(ref), empty ? [316] : [], JSON.stringify(ref));
});
test("RT2-04 field list validated; __proto__ is a normal field name", () => {
  const base = () => mkdoc([mkrow({ id: "a" })]);
  const dup = base(); dup.Fields.push({ name: "element_id" }); dup.Values[0].push("shadow");
  for (const fields of [dup.Fields, [{ name: "" }], [{ x: 1 }], ["element_id"], []]) { const d = base(); d.Fields = fields; assert.throws(() => V.behtml_validator_audit_document(d), e => e.code === 301); }
  const ok = base(); ok.Fields.push({ name: "__proto__" }, { name: "constructor" }); ok.Values[0].push({ x: 1 }, 2);
  assert.deepEqual(V.behtml_validator_audit_document(ok), []);
});
test("RT2-06 a policy that was not built by the library is refused", () => {
  assert.throws(() => V.behtml_validator_audit_document(mkdoc([mkrow({ id: "a" })]), { policy: { severity: {} } }), e => e.code === 301);
});
