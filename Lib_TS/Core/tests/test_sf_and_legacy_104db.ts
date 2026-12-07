/**
 * Library:        test_sf_and_legacy_104db.ts
 * Family:         Core
 * Description:    TypeScript parity test suite for SF (104SF/105SF) and legacy 104db isolation.
 * Version:        1.0.0
 * Release_Version: 310
 * Date:           2026-12-06
 */
import * as assert from "assert";
import {
  sfCoreAddRecord,
  sfCoreCreateDocument,
  sfCoreDefineField,
  sfCoreDeleteRecord,
  sfCoreFieldMapIsFresh,
  sfCoreGetFieldMap,
} from "../lib_bejson_Core_sf_core";
import { validateSFDocument } from "../lib_bejson_Core_sf_validator";
import { legacyDbCreate104db, legacyDbUpgradeTo105SF } from "../lib_bejson_Core_legacy_104db_core";
import { validateLegacyDBDocument } from "../lib_bejson_Core_legacy_104db_validator";

const doc = sfCoreCreateDocument({
  Depts: [sfCoreDefineField("name", "string")],
  Emps: [
    sfCoreDefineField("name", "string"),
    sfCoreDefineField("dept_fk", "string", { fk_target_entity: "Depts", fk_on_delete: "cascade" }),
  ],
});
assert.strictEqual(sfCoreFieldMapIsFresh(doc), true);
const dId = String(sfCoreAddRecord(doc, "Depts", { name: "Core" }));
const eId = String(sfCoreAddRecord(doc, "Emps", { name: "Ada", dept_fk: dId }));
assert.strictEqual(validateSFDocument(doc).valid, true);
const rep = sfCoreDeleteRecord(doc, "Depts", dId);
assert.deepStrictEqual(rep.deleted.Emps, [eId]);

const legacy = legacyDbCreate104db(
  ["Meta", "Item"],
  [
    { name: "Record_Type_Parent", type: "string" },
    { name: "title", type: "string", Record_Type_Parent: "Meta" },
    { name: "n", type: "integer", Record_Type_Parent: "Item" },
  ],
  [["Meta", "App", null], ["Item", null, 42]]
);
assert.strictEqual(validateLegacyDBDocument(legacy).valid, true);
const up = legacyDbUpgradeTo105SF(legacy);
assert.strictEqual(validateSFDocument(up).valid, true);
assert.strictEqual(sfCoreGetFieldMap(up).format_version, "105SF");
console.log("TS SF & legacy 104db tests: PASS");
