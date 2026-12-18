/**
 * Library:         test_ai_core_smoke.ts
 * Family:          AI_Core
 * Module Purpose:  Smoke test for Lib_TS/AI_Core (errors, models, core_bridge, features_common).
 * Version:         1.0.0
 * Release_Version: 320
 * Date:            2026-12-16
 * Author:          Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
 * Format_Creator:  Elton Boehnen
 * RELATIONAL_ID:   0b7e5d31-62c4-4f98-8a1d-c4e93f27a650
 */
import * as ai from "../index";

declare const process: { exit(code: number): never };
declare const console: { log(...a: unknown[]): void; error(...a: unknown[]): void };

let passed = 0;
let failed = 0;
function check(name: string, cond: boolean): void {
  if (cond) { passed++; } else { failed++; console.error("FAIL: " + name); }
}

check("error block base is 200", ai.ERR_AI_BASE === 200);
check("default model resolves", ai.Resolve_Model_Identifier(ai.DEFAULT_TEXT_MODEL_ID) === ai.DEFAULT_TEXT_MODEL_ID);
check("active models listed", ai.List_Active_Gemini_Models().length > 0);
check("estimate_tokens empty", ai.estimate_tokens("") === 0);
check("estimate_tokens min 1", ai.estimate_tokens("a") === 1);
check("json fenced extraction", JSON.stringify(ai.extract_json_payload("x\n```json\n{\"a\":1}\n```")) === "{\"a\":1}");
check("json bad returns null", ai.extract_json_payload("not json") === null);
const xml = ai.extract_xml_blocks("<a>1</a><a>2</a><b>3</b>");
check("xml blocks", xml["a"].length === 2 && xml["b"][0] === "3");
check("is_105_series", ai.is_105_series_version("105a") && !ai.is_105_series_version("104"));
check("uuid shape", /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/.test(ai.core_generate_uuid()));
check("boundary sanitize strips ws", ai.core_sanitize_boundary({ " k ": " v " })["k" as never] === "v");
const doc = ai.core_new_document("105", "T", [["n", "string"]]);
ai.core_add_record(doc, { n: "x" });
check("new doc validates", ai.core_validate(doc).length === 0);
check("rows_as_dicts", ai.core_rows_as_dicts(doc as never)[0]["n"] === "x");
console.log(`AI_Core TS smoke: ${passed} passed, ${failed} failed`);
process.exit(failed === 0 ? 0 : 1);
