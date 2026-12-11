/**
 * Library:        test_adversarial_remediation.ts
 * Family:         Core
 * Description:    Regression tests for the 2026-10 adversarial review: 105 column mapping
 *                 (resolveFieldIndex / writeCell / removeField / field map / FK cascade) and
 *                 key-cache hygiene.
 * Version:        1.0.0
 * Date:           2026-10-09
 * Author:         Elton Boehnen
 * Contact:        eltonboehnen@gmail.com | boehnenelton2024.pages.dev | github.com/boehnenelton
 * Format_Creator: Elton Boehnen
 * RELATIONAL_ID:  8a6c43c7-0d50-467f-9b67-4e00f7bca294
 * Release_Version: 320
 */
import * as assert from "assert";
import { resolveFieldIndex, writeCell, removeField } from "../lib_bejson_Core_bejson_core_105";
import { bejson_core_get_field_cache } from "../lib_bejson_Core_bejson_field_map";
import { clearKeyCache } from "../lib_bejson_Core_bejson_core";

let n = 0;
const t = (name: string, fn: () => void) => { fn(); n++; console.log("  ok - " + name); };
const doc105 = (): any => ({
  Format: "BEJSON", Format_Version: "105", Format_Creator: "Elton Boehnen", Records_Type: ["User"],
  Fields: [{ name: "user_id", type: "string", field_uuid: "00000001-0000-4000-8000-000000000001" },
           { name: "email", type: "string", field_uuid: "00000002-0000-4000-8000-000000000002" }],
  Values: [["00000003-0000-4000-8000-000000000003", "usr_1", "usr@test.com"]],
});

t("105 resolveFieldIndex: user_id=1, email=2", () => {
  const d = doc105();
  assert.strictEqual(resolveFieldIndex(d, "user_id"), 1);
  assert.strictEqual(resolveFieldIndex(d, "email"), 2);
});
t("105 writeCell hits the named field only", () => {
  const r = writeCell(doc105(), "00000003-0000-4000-8000-000000000003", "00000001-0000-4000-8000-000000000001", "usr_2");
  assert.strictEqual(r.col, 1);
  assert.deepStrictEqual(r.doc.Values[0], ["00000003-0000-4000-8000-000000000003", "usr_2", "usr@test.com"]);
});
t("105 field-map byNameRow lines up with the row", () => {
  const d = doc105();
  const m = bejson_core_get_field_cache(d).byNameRow;
  assert.strictEqual(d.Values[0][m.get("user_id")!], "usr_1");
  assert.strictEqual(d.Values[0][m.get("email")!], "usr@test.com");
});
t("105 removeField removes the right column; unknown field throws", () => {
  const d2 = removeField(doc105(), "user_id");
  assert.deepStrictEqual(d2.Values[0], ["00000003-0000-4000-8000-000000000003", "usr@test.com"]);
  assert.throws(() => removeField(doc105(), "nonexistent_field"));
});
t("clearKeyCache is exported", () => { assert.strictEqual(typeof clearKeyCache, "function"); clearKeyCache(); });

console.log("TS adversarial-remediation tests passed: " + n);
