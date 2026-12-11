/**
 * Library:         test_parity.js
 * Family:          BEHTML
 * Module Purpose:  Replay the Python-generated fixtures through the JS validator and require identical findings (code, rule, severity, element) and identical hard-error behaviour.
 * Architecture:    BEHTML on BEJSON 105; Node built-in test runner, no dependencies.
 * Version:         1.0.1
 * Release_Version: 320
 * Date:            2026-12-07
 * Author:          Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
 * Format_Creator:  Elton Boehnen
 * RELATIONAL_ID:   5e1c7b3a-9d02-4f68-b1a7-0c4d8e2f6a93
 */
"use strict";
const test = require("node:test"), assert = require("node:assert/strict"), path = require("node:path"), fs = require("node:fs");
const V = require("../lib_bejson_BEHTML_validator.js"), C = require("../lib_bejson_BEHTML_core.js");
const cases = JSON.parse(fs.readFileSync(path.join(__dirname, "parity_fixtures.json"), "utf8"));

for (const c of cases) {
  test(`parity: ${c.doc_name} / ${c.policy_name} / strict=${c.strict_types}`, () => {
    const policy = C.behtml_core_build_z_policy(c.policy);
    const got = V.behtml_validator_audit_document(c.doc, { strict_types: c.strict_types, policy }).map(f => [f.code, f.rule, f.severity, f.element_id]);
    assert.deepEqual(got, c.expected);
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
