/**
 * Library:         test_parity.ts
 * Family:          BEHTML
 * Module Purpose:  Replay the Python-generated parity fixtures through the TypeScript validator and require identical findings (code, rule, severity, element), identical hard-error behaviour and identical policy errors; plus the red-team regressions.
 * Architecture:    BEHTML on BEJSON 105; plain Node (no test framework), same PASS/FAIL protocol as the Core TS tests.
 * Version:         1.1.1
 * Release_Version: 350
 * Date:            2026-12-19
 * Author:          Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
 * Format_Creator:  Elton Boehnen
 * RELATIONAL_ID:   7b3e9d14-5a62-4c08-8f1d-0e4c6a2b9d35
 * Fixtures:        env BEHTML_PARITY_FIXTURES, else Lib_JS/BEHTML/tests/parity_fixtures.json found by walking up from this file or the cwd.
 */
import * as assert from "assert";
import * as fs from "fs";
import * as path from "path";
import * as V from "../lib_bejson_BEHTML_validator";
import * as C from "../lib_bejson_BEHTML_core";

function findFixtures(): string {
  const env = process.env.BEHTML_PARITY_FIXTURES;
  if (env && fs.existsSync(env)) return env;
  for (const start of [__dirname, process.cwd()]) {
    let dir = start;
    for (let i = 0; i < 12; i++) {
      const cand = path.join(dir, "Lib_JS", "BEHTML", "tests", "parity_fixtures.json");
      if (fs.existsSync(cand)) return cand;
      const up = path.dirname(dir);
      if (up === dir) break;
      dir = up;
    }
  }
  throw new Error("parity_fixtures.json not found; set BEHTML_PARITY_FIXTURES");
}
const cases: any[] = JSON.parse(fs.readFileSync(findFixtures(), "utf8"));

let ran = 0, failed = 0;
function t(name: string, fn: () => void): void {
  ran++;
  try { fn(); } catch (e: any) { failed++; process.stderr.write("FAIL " + name + ": " + String(e && e.message).slice(0, 300) + "\n"); }
}

// ---- fixture replay -----------------------------------------------------------
for (const c of cases) {
  t(`parity: ${c.doc_name} / ${c.policy_name} / strict=${c.strict_types}`, () => {
    if (c.expected && c.expected.policy_error) {
      if (c.expected.policy_error === "raises") assert.throws(() => C.behtml_core_build_z_policy(c.policy));
      else assert.doesNotThrow(() => C.behtml_core_build_z_policy(c.policy));
      return;
    }
    const policy = C.behtml_core_build_z_policy(c.policy);
    const run = () => V.behtml_validator_audit_document(c.doc, { strict_types: c.strict_types, policy });
    if (c.expected && c.expected.raises !== undefined) { assert.throws(run, (e: any) => e.code === c.expected.raises); return; }
    assert.deepStrictEqual(run().map((f: any) => [f.code, f.rule, f.severity, f.element_id]), c.expected);
  });
}
process.stdout.write("PASS fixture replay (" + cases.length + " cases)\n");

// ---- helpers ------------------------------------------------------------------
const FIELDS = ["element_id", "element_type", "y_start", "y_span", "x_start", "x_span", "z_layer", "z_half", "bem_modifiers", "content_ref", "parent_id_fk", "is_active", "content_kind"];
const mkdoc = (rows: any[]): any => ({ Format: "BEJSON", Format_Version: "105", Records_Type: ["BEHTMLElement"], Fields: FIELDS.map(name => ({ name })), Values: rows });
const mkrow = (o: any): any[] => ["u-" + o.id, o.id, o.t || "card", o.y ?? 0, o.ys ?? 1, o.x ?? 0, o.xs ?? 1, o.z ?? 1, o.h ?? false, null, o.ref ?? null, o.p ?? null, false, "text"];
const timed = <T>(f: () => T): [T, number] => { const t0 = Date.now(); const r = f(); return [r, (Date.now() - t0) / 1000]; };
const audit = (doc: any, policy?: any) => V.behtml_validator_audit_document(doc, policy ? { policy } : {});
const quiet = (extra: any, sev: any = {}) => C.behtml_core_build_z_policy({ severity: { nesting_not_above: "off", skipped_layer: "off", semantic_mismatch: "off", layer_crowded: "off", ...sev }, ...extra });
function tree(levels: number): any {
  const rows: any[] = []; let cur: string[] = [];
  for (let i = 0; i < 8; i++) { rows.push(mkrow({ id: "L0_" + i, t: "card", ys: 1000, x: i, z: 1 })); cur.push("L0_" + i); }
  for (let l = 1; l < levels; l++) { const nxt: string[] = []; for (const p of cur) for (let k = 0; k < 8; k++) { const id = `L${l}_${p}_${k}`; rows.push(mkrow({ id, t: l === levels - 1 ? "button" : "panel", ys: l === levels - 1 ? 900 : 1000, x: k, z: Math.min(l + 1, 5), p })); nxt.push(id); } cur = nxt; }
  return mkdoc(rows);
}

// ---- core math and policy -----------------------------------------------------
t("z math", () => {
  assert.strictEqual(C.behtml_core_z_depth_px(4), 128);
  assert.strictEqual(C.behtml_core_z_depth_px(3, true), 112);
  assert.deepStrictEqual(C.behtml_core_z_from_depth_px(48), [1, true]);
  assert.strictEqual(C.behtml_core_z_css(2), "z-index:64;");
  assert.throws(() => C.behtml_core_z_from_depth_px(17), (e: any) => e.code === 319);
  assert.throws(() => C.behtml_core_z_validate(true, false), (e: any) => e.code === 319);
  assert.deepStrictEqual(C.behtml_core_z_scrim_slot(4), [3, true]);
});
t("policy typos rejected", () => {
  for (const bad of [{ severity: { nonsense: "soft" } }, { severity: { skipped_layer: "maybe" } }, { bogus: 1 }]) assert.throws(() => C.behtml_core_build_z_policy(bad));
});
t("untrusted preset", () => {
  const p = C.behtml_core_untrusted_policy({ max_elements: 10 });
  assert.deepStrictEqual([p.max_elements, p.max_nesting_depth, p.max_rows, p.level("absolute_collision"), p.max_collision_work], [10, 16, 1024, "hard", 5000000]);
});

// ---- red-team regressions -----------------------------------------------------
t("RT-01 huge y_span: hard finding, no cell loop", () => {
  const [f, secs] = timed(() => audit(mkdoc([mkrow({ id: "big", ys: 1e13, xs: 8 })])));
  assert.ok(secs < 1, `took ${secs}s`);
  assert.ok(f.some((x: any) => x.code === 307 && x.severity === "hard"));
});
t("RT-02/03 deep chain and long cycle are linear", () => {
  const rows: any[] = [mkrow({ id: "e0" })];
  for (let i = 1; i < 3000; i++) rows.push(mkrow({ id: "e" + i, t: "panel", p: "e" + (i - 1), z: Math.min(i + 1, 31) }));
  const [f, secs] = timed(() => audit(mkdoc(rows)));
  assert.ok(secs < 3, `chain took ${secs}s`);
  assert.ok(f.some((x: any) => x.code === 329 && x.severity === "hard"));
  const n = 5000, cyc: any[] = []; for (let i = 0; i < n; i++) cyc.push(mkrow({ id: "c" + i, p: "c" + ((i + 1) % n) }));
  const [g, s3] = timed(() => audit(mkdoc(cyc), C.behtml_core_build_z_policy({ max_elements: 100000, severity: { limits: "off" } })));
  assert.ok(s3 < 3, `cycle took ${s3}s`);
  assert.strictEqual(g.filter((x: any) => x.code === 328).length, 1);
});
t("RT-04 hostile types become hard findings", () => {
  for (const id of [["x"], { a: 1 }, 5, true]) {
    const r = mkrow({ id: "a" }); r[1] = id;
    assert.ok(audit(mkdoc([r])).some((x: any) => x.code === 301 && x.severity === "hard"), JSON.stringify(id));
  }
});
t("RT-05 backslash and protocol-relative URLs rejected", () => {
  for (const ref of ["/\\evil.example", "\\\\evil.example", "//evil.example", "javascript:alert(1)"])
    assert.throws(() => V.behtml_validator_validate_document(mkdoc([mkrow({ id: "l", t: "link", z: 2, ref })])), (e: any) => e.code === 315, ref);
  assert.deepStrictEqual(audit(mkdoc([mkrow({ id: "l", t: "link", z: 2, ref: "/docs/a" })])), []);
});
t("RT-06 prototype-named types and policy keys", () => {
  for (const ty of ["constructor", "__proto__", "toString", "hasOwnProperty", "valueOf"])
    assert.deepStrictEqual(audit(mkdoc([mkrow({ id: "a", t: ty })])).map((f: any) => f.rule), ["element_type"]);
  for (const k of ["constructor", "toString", "__proto__"]) assert.throws(() => C.behtml_core_build_z_policy({ severity: { [k]: "soft" } }));
});
t("RT2-01 collision work budget", () => {
  const [f, secs] = timed(() => audit(tree(5), quiet({ max_elements: 100000 })));
  const budgetSecs = Number(process.env.BEHTML_RT201_BUDGET_S || 30);
  assert.ok(secs < budgetSecs, `took ${secs}s (budget ${budgetSecs}s)`);
  assert.strictEqual(f.filter((x: any) => x.rule === "limits" && x.code === 329 && x.severity === "hard").length, 1);
  const small = tree(3);
  assert.strictEqual(audit(small, quiet({})).filter((x: any) => x.severity === "hard").length, 0);
  assert.strictEqual(audit(small, quiet({ max_collision_work: 1000 })).filter((x: any) => x.rule === "limits").length, 1);
  assert.strictEqual(audit(small, quiet({ max_collision_work: 1000 }, { limits: "off" })).filter((x: any) => x.rule === "limits").length, 0);
});
t("RT2-02 JSON 2 and 2.0 are the same number", () => {
  const r = mkrow({ id: "a", xs: 2 }); r[5] = 2.0;
  assert.deepStrictEqual(audit(mkdoc([r])), []);
  assert.strictEqual(C.behtml_core_build_z_policy({ crowd_limit: 10.0 }).crowd_limit, 10);
  assert.throws(() => C.behtml_core_build_z_policy({ crowd_limit: 10.5 }));
});
t("RT2-03 whitespace set matches Python exactly", () => {
  const bind = (ref: string) => { const r = mkrow({ id: "a", t: "label", ref }); r[13] = "field_binding"; return audit(mkdoc([r])).map((f: any) => f.code); };
  for (const [ref, empty] of [["\ufeff", false], ["\x1f", false], ["\x85", false], ["\u00a0", true], [" \t\n", true], ["\u3000", true], ["\u2028", true], ["x", false]] as [string, boolean][])
    assert.deepStrictEqual(bind(ref), empty ? [316] : [], JSON.stringify(ref));
});
t("RT2-04 field list validated; __proto__ is a normal field name", () => {
  const base = () => mkdoc([mkrow({ id: "a" })]);
  const dup = base(); dup.Fields.push({ name: "element_id" }); dup.Values[0].push("shadow");
  for (const fields of [dup.Fields, [{ name: "" }], [{ x: 1 }], ["element_id"], []]) { const d = base(); d.Fields = fields; assert.throws(() => audit(d), (e: any) => e.code === 301); }
  const ok = base(); ok.Fields.push({ name: "__proto__" }, { name: "constructor" }); ok.Values[0].push({ x: 1 }, 2);
  assert.deepStrictEqual(audit(ok), []);
});
t("RT2-06 a policy that was not built by the library is refused", () => {
  assert.throws(() => audit(mkdoc([mkrow({ id: "a" })]), { severity: {} }), (e: any) => e.code === 301);
});

process.stdout.write("Ran " + ran + " tests\n");
if (failed) { process.stderr.write(failed + " failed\n"); process.exit(1); }
