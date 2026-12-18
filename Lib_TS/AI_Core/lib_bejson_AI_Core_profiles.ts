/**
 * Library:         lib_bejson_AI_Core_profiles.ts
 * Family:          AI_Core
 * Module Purpose:  Core AI Profile Data Layer on BEJSON 105 (AI_Profile_v3, 19 canonical fields).
 *                  Every read/write goes through the Core bridge and O(1) Core field map; record_uuid
 *                  is implicit column 0. Enforces two-tier permissive validation (tolerates extra
 *                  client/extension columns while rejecting Mode / Record_Type_Parent) and includes
 *                  non-destructive legacy 104/104a -> 105 AI_Profile_v3 migration.
 * Architecture:    BEJSON 105 Multi-AI Gateway (TypeScript Parity of Lib_PY/AI_Core)
 * Version:         3.1.0
 * Release_Version: 320
 * Date:            2026-12-16
 * Author:          Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
 * Format_Creator:  Elton Boehnen
 * RELATIONAL_ID:   56381977-f502-406e-a6f9-bc1a25bbcee1
 */

import {
  core_add_record,
  core_field_map,
  core_new_document,
  core_rows_as_dicts,
  core_sanitize_boundary,
  core_validate,
  type BEJSON105Document,
} from "./lib_bejson_AI_Core_core_bridge";
import {
  AIException,
  ERR_AI_PROFILE_INVALID,
  ERR_AI_PROFILE_MIGRATION_FAILED,
  ERR_AI_PROFILE_NOT_FOUND,
} from "./lib_bejson_AI_Core_errors";
import { DEFAULT_TEXT_MODEL, Resolve_Model_Identifier } from "./lib_bejson_AI_Core_models";

export const VERSION = "3.1.0";
export const RECORDS_TYPE_V3 = "AI_Profile_v3";
export const LEGACY_PARENT_FIELD = "Record_Type_Parent";
export const FORBIDDEN_FIELDS: ReadonlyArray<string> = Object.freeze([LEGACY_PARENT_FIELD, "Mode"]);
export const VALID_THINKING_LEVELS: ReadonlySet<string> = new Set(["LOW", "MEDIUM", "HIGH"]);
export const DEFAULT_JOB_TYPE = "standard";

// Core Profile v3.1.0 (19 canonical fields)
export const CORE_PROFILE_FIELDS: ReadonlyArray<readonly [string, string]> = Object.freeze([
  ["Name", "string"],
  ["Archetype", "string"],
  ["Persona", "string"],
  ["System_Instruction", "string"],
  ["Active", "boolean"],
  ["Model_Id", "string"],
  ["Temperature", "number"],
  ["Top_P", "number"],
  ["Top_K", "integer"],
  ["Max_Response_Tokens", "integer"],
  ["Stop_Sequences", "array"],
  ["Thinking_Supported", "boolean"],
  ["Thinking_Level", "string"],
  ["Include_Thoughts", "boolean"],
  ["Structured_Thoughts_Enabled", "boolean"],
  ["Forbidden_Topics", "array"],
  ["Contextual_Knowledge", "string"],
  ["Job_Type", "string"],
  ["Job_Instructions", "string"],
]);

// Fields added in v3.1.0: always stamped on new/upgraded profiles, tolerated if absent on v3.0 files.
export const OPTIONAL_COMPAT_CORE_FIELDS: ReadonlySet<string> = new Set(["Job_Type", "Job_Instructions"]);

// Optional embedded parser/renderer storage columns
export const OPTIONAL_PARSER_FIELDS: ReadonlyArray<readonly [string, string]> = Object.freeze([
  ["Parser_Language", "string"],
  ["Parser", "string"],
  ["Renderer", "string"],
]);

export interface CoreProfileResolved {
  record_uuid?: string;
  Name: string;
  Archetype: string;
  Persona: string;
  System_Instruction: string;
  Active: boolean;
  Model_Id: string;
  Temperature: number;
  Top_P: number | null;
  Top_K: number | null;
  Max_Response_Tokens: number;
  Stop_Sequences: string[];
  Thinking_Supported: boolean;
  Thinking_Level: string;
  Include_Thoughts: boolean;
  Structured_Thoughts_Enabled: boolean;
  Forbidden_Topics: string[];
  Contextual_Knowledge: string;
  Job_Type: string;
  Job_Instructions: string;
  [extra: string]: unknown;
}

export const CORE_PROFILE_DEFAULTS: Readonly<Record<string, unknown>> = Object.freeze({
  Active: true,
  Model_Id: DEFAULT_TEXT_MODEL,
  Temperature: 1.0,
  Top_P: 0.95,
  Top_K: 40,
  Max_Response_Tokens: 42000,
  Stop_Sequences: [],
  Thinking_Supported: true,
  Thinking_Level: "MEDIUM",
  Include_Thoughts: false,
  Structured_Thoughts_Enabled: false,
  Forbidden_Topics: [],
  Contextual_Knowledge: "",
  Job_Type: DEFAULT_JOB_TYPE,
  Job_Instructions: "",
});

const CORE_NAMES = new Set(CORE_PROFILE_FIELDS.map(([n]) => n));
const OPTIONAL_PARSER_NAMES = new Set(OPTIONAL_PARSER_FIELDS.map(([n]) => n));

export const RECOGNIZED_EXTENSION_FIELD_TYPES: Readonly<Record<string, string>> = Object.freeze({
  Structured_Output_Enabled: "boolean",
  Output_Instruction: "string",
  Output_Example: "string",
  Persona_Depth_Enabled: "boolean",
  Backstory_Subtleties_Quirks: "string",
  Cognitive_Biases_Blindspots: "string",
  Speech_Cadence_Lexicon: "string",
  Emotional_Triggers_Escalation: "string",
  Implicit_Lore_Anchors: "string",
  Relationship_Stance: "string",
  Irritations: "array",
  Pleasures: "array",
  Stability: "integer",
  Starting_Temper: "integer",
  Tools_Enabled: "boolean",
  Code_Execution_Enabled: "boolean",
  Function_Declarations: "array",
  Tool_Loop_Max_Turns: "integer",
  Safety_Override_Enabled: "boolean",
  Safety_Settings: "array",
  Interactions_Extension_Enabled: "boolean",
  Session_Chaining_Enabled: "boolean",
  Background_Execution: "boolean",
  Avatar_Type: "string",
  Avatar_Source_Url: "string",
  Avatar_Data: "string",
  Subagents_Enabled: "boolean",
  Subagent_Role: "string",
  Subagent_Description: "string",
  Workspace_Mode: "string",
  Model_Override: "string",
  Tool_Allowlist: "array",
  Max_Concurrent_Subagents: "integer",
  Max_Turn_Budget: "integer",
  Handoff_Schema: "string",
});

export type ProfileValidatorHook = (doc: Record<string, unknown>) => string[];

const VALIDATOR_HOOKS: ProfileValidatorHook[] = [];

export function ai_profiles_register_validator_hook(hook: ProfileValidatorHook): void {
  if (!VALIDATOR_HOOKS.includes(hook)) {
    VALIDATOR_HOOKS.push(hook);
  }
}

function defaultCopy(key: string): unknown {
  const val = CORE_PROFILE_DEFAULTS[key];
  return Array.isArray(val) ? [...val] : val;
}

/**
 * Two-tier permissive validator for AI_Profile_v3 (BEJSON 105).
 * Returns [] when valid. Extra/unknown extension columns are tolerated and ignored.
 */
export function ai_profiles_problems(doc: unknown): string[] {
  if (!doc || typeof doc !== "object" || Array.isArray(doc)) {
    return ["document must be an object"];
  }
  const d = doc as Record<string, unknown>;
  const problems: string[] = [];

  for (const err of core_validate(d)) {
    problems.push(`core: ${err}`);
  }

  const fmtVer = String(d.Format_Version ?? "").trim();
  if (fmtVer !== "105") {
    problems.push(`Format_Version must be "105", is ${JSON.stringify(d.Format_Version)}`);
  }

  const recTypes = Array.isArray(d.Records_Type) ? d.Records_Type : [];
  if (recTypes.length !== 1 || String(recTypes[0]).trim() !== RECORDS_TYPE_V3) {
    problems.push(`Records_Type must be ["${RECORDS_TYPE_V3}"], is ${JSON.stringify(d.Records_Type)}`);
  }

  const declared: Record<string, unknown> = {};
  if (Array.isArray(d.Fields)) {
    for (const entry of d.Fields) {
      if (entry && typeof entry === "object" && typeof (entry as Record<string, unknown>).name === "string") {
        const f = entry as Record<string, unknown>;
        declared[String(f.name).trim()] = typeof f.type === "string" ? f.type.trim() : f.type;
      }
    }
  }

  const fmap = problems.length === 0 ? core_field_map(d) : {};

  for (const [fieldName, fieldType] of CORE_PROFILE_FIELDS) {
    if (!(fieldName in declared)) {
      if (!OPTIONAL_COMPAT_CORE_FIELDS.has(fieldName)) {
        problems.push(`missing required core field ${fieldName}`);
      }
    } else if (declared[fieldName] !== fieldType) {
      problems.push(`field ${fieldName} must be ${fieldType}, is ${declared[fieldName]}`);
    } else if (Object.keys(fmap).length > 0 && !(fieldName in fmap)) {
      problems.push(`field ${fieldName} missing from Core field map`);
    }
  }

  for (const [name, ftype] of OPTIONAL_PARSER_FIELDS) {
    if (name in declared && declared[name] !== ftype) {
      problems.push(`optional field ${name} must be ${ftype}, is ${declared[name]}`);
    }
  }

  for (const [name, ftype] of Object.entries(RECOGNIZED_EXTENSION_FIELD_TYPES)) {
    if (name in declared && declared[name] !== ftype) {
      problems.push(`extension field ${name} must be ${ftype}, is ${declared[name]}`);
    }
  }

  if (LEGACY_PARENT_FIELD in declared) {
    problems.push(`${LEGACY_PARENT_FIELD} is a 104-only column and must not appear in a 105 profile`);
  }
  if ("Mode" in declared) {
    problems.push("Mode is deprecated and forbidden in profiles");
  }

  const rows = d.Values;
  if (!Array.isArray(rows) || rows.length === 0) {
    problems.push("profile has no record");
  } else if (problems.length === 0) {
    const nameIdx = fmap.Name;
    const levelIdx = fmap.Thinking_Level;
    const tempIdx = fmap.Temperature;
    const topPIdx = fmap.Top_P;
    const topKIdx = fmap.Top_K;
    const maxTokIdx = fmap.Max_Response_Tokens;

    for (let rIdx = 0; rIdx < rows.length; rIdx += 1) {
      const row = rows[rIdx];
      if (!Array.isArray(row)) {
        problems.push(`record ${rIdx} is not an array`);
        continue;
      }
      if (nameIdx !== undefined && nameIdx < row.length) {
        const rawName = row[nameIdx];
        if (typeof rawName !== "string" || !rawName.trim()) {
          problems.push(`record ${rIdx}: Name must be a non-empty string`);
        }
      }
      if (levelIdx !== undefined && levelIdx < row.length) {
        const rawLevel = row[levelIdx];
        if (
          rawLevel !== null &&
          rawLevel !== undefined &&
          (typeof rawLevel !== "string" || !VALID_THINKING_LEVELS.has(rawLevel.trim().toUpperCase()))
        ) {
          problems.push(`record ${rIdx}: Thinking_Level must be LOW, MEDIUM, or HIGH`);
        }
      }
      if (tempIdx !== undefined && tempIdx < row.length) {
        const rawTemp = row[tempIdx];
        if (rawTemp !== null && rawTemp !== undefined) {
          if (typeof rawTemp !== "number" || !Number.isFinite(rawTemp)) {
            problems.push(`record ${rIdx}: Temperature must be number or null`);
          } else if (rawTemp < 0.0 || rawTemp > 2.0) {
            problems.push(`record ${rIdx}: Temperature must be within 0.0..2.0`);
          }
        }
      }
      if (topPIdx !== undefined && topPIdx < row.length) {
        const rawTopP = row[topPIdx];
        if (
          rawTopP !== null &&
          rawTopP !== undefined &&
          (typeof rawTopP !== "number" || !Number.isFinite(rawTopP) || rawTopP < 0.0 || rawTopP > 1.0)
        ) {
          problems.push(`record ${rIdx}: Top_P must be number within 0.0..1.0`);
        }
      }
      if (topKIdx !== undefined && topKIdx < row.length) {
        const rawTopK = row[topKIdx];
        if (rawTopK !== null && rawTopK !== undefined && (typeof rawTopK !== "number" || !Number.isInteger(rawTopK) || rawTopK < 1)) {
          problems.push(`record ${rIdx}: Top_K must be integer >= 1`);
        }
      }
      if (maxTokIdx !== undefined && maxTokIdx < row.length) {
        const rawMaxTok = row[maxTokIdx];
        if (
          rawMaxTok !== null &&
          rawMaxTok !== undefined &&
          (typeof rawMaxTok !== "number" || !Number.isInteger(rawMaxTok) || rawMaxTok < 1)
        ) {
          problems.push(`record ${rIdx}: Max_Response_Tokens must be integer >= 1`);
        }
      }
    }
  }

  for (const hook of VALIDATOR_HOOKS) {
    for (const hp of hook(d)) {
      if (!problems.includes(hp)) {
        problems.push(hp);
      }
    }
  }

  return problems;
}

export function ai_profiles_validate(doc: unknown): boolean {
  return ai_profiles_problems(doc).length === 0;
}

export interface CreateProfileOptions {
  Active?: boolean;
  Model_Id?: string;
  Temperature?: number | null;
  Top_P?: number | null;
  Top_K?: number | null;
  Max_Response_Tokens?: number;
  Stop_Sequences?: string[];
  Thinking_Supported?: boolean;
  Thinking_Level?: string;
  Include_Thoughts?: boolean;
  Structured_Thoughts_Enabled?: boolean;
  Forbidden_Topics?: string[];
  Contextual_Knowledge?: string;
  Job_Type?: string;
  Job_Instructions?: string;
  Parser_Language?: string;
  Parser?: string;
  Renderer?: string;
  [key: string]: unknown;
}

/**
 * Create a canonical BEJSON 105 AI_Profile_v3 document via Core Bridge.
 */
export function ai_profiles_create(
  name: string,
  archetype: string,
  persona: string,
  instruction: string,
  kwargs: CreateProfileOptions = {},
): BEJSON105Document {
  if (typeof name !== "string" || !name.trim()) {
    throw new AIException(ERR_AI_PROFILE_INVALID, "Name must be a non-empty string");
  }
  const cleanKwargs: Record<string, unknown> = {};
  for (const [k, v] of Object.entries(kwargs)) {
    const cleanKey = k.trim();
    if (!CORE_NAMES.has(cleanKey) && !OPTIONAL_PARSER_NAMES.has(cleanKey)) {
      throw new AIException(ERR_AI_PROFILE_INVALID, `unknown profile field: ${cleanKey}`);
    }
    cleanKwargs[cleanKey] = v;
  }

  const values: Record<string, unknown> = {};
  for (const k of Object.keys(CORE_PROFILE_DEFAULTS)) {
    values[k] = defaultCopy(k);
  }
  values.Name = name.trim();
  values.Archetype = String(archetype ?? "").trim();
  values.Persona = String(persona ?? "").trim();
  values.System_Instruction = String(instruction ?? "").trim();

  for (const [key, val] of Object.entries(cleanKwargs)) {
    if (CORE_NAMES.has(key)) {
      if (key === "Model_Id" && typeof val === "string" && val.trim()) {
        values[key] = Resolve_Model_Identifier(val);
      } else if (key === "Thinking_Level" && typeof val === "string" && val.trim()) {
        values[key] = val.trim().toUpperCase();
      } else {
        values[key] = val;
      }
    }
  }

  const fields: Array<readonly [string, string]> = [
    ...CORE_PROFILE_FIELDS,
    ...OPTIONAL_PARSER_FIELDS.filter(([optName]) => cleanKwargs[optName] !== undefined && cleanKwargs[optName] !== null),
  ];

  const doc = core_new_document("105", RECORDS_TYPE_V3, fields);
  for (const [optName] of OPTIONAL_PARSER_FIELDS) {
    if (cleanKwargs[optName] !== undefined && cleanKwargs[optName] !== null) {
      values[optName] = cleanKwargs[optName];
    }
  }

  try {
    core_add_record(doc, values);
  } catch (err) {
    const detail = err instanceof AIException ? err.detail : String(err);
    throw new AIException(ERR_AI_PROFILE_INVALID, detail);
  }

  const problems = ai_profiles_problems(doc);
  if (problems.length > 0) {
    throw new AIException(ERR_AI_PROFILE_INVALID, problems.join("; "));
  }
  return doc;
}

export function ai_profiles_get_field_map(profile: Record<string, unknown>): Record<string, number> {
  return core_field_map(profile);
}

export function ai_profiles_row(profile: Record<string, unknown>, recordIndex = 0): Record<string, unknown> {
  const rows = core_rows_as_dicts(profile);
  if (recordIndex < 0 || recordIndex >= rows.length) {
    throw new AIException(ERR_AI_PROFILE_NOT_FOUND, `record ${recordIndex}`);
  }
  return { ...rows[recordIndex] };
}

export function ai_profiles_resolve_core(profile: Record<string, unknown>, recordIndex = 0): CoreProfileResolved {
  const raw = ai_profiles_row(profile, recordIndex);
  const resolved: Record<string, unknown> = { record_uuid: raw.record_uuid };

  for (const [fieldName] of CORE_PROFILE_FIELDS) {
    let val = raw[fieldName];
    if ((val === null || val === undefined) && fieldName in CORE_PROFILE_DEFAULTS) {
      val = defaultCopy(fieldName);
    } else if (fieldName in CORE_PROFILE_DEFAULTS && Array.isArray(val)) {
      val = [...val];
    }
    resolved[fieldName] = val;
  }

  const modelRaw = resolved.Model_Id;
  resolved.Model_Id =
    typeof modelRaw === "string" && modelRaw.trim() ? Resolve_Model_Identifier(modelRaw) : DEFAULT_TEXT_MODEL;

  const levelRaw = resolved.Thinking_Level;
  resolved.Thinking_Level =
    typeof levelRaw === "string" && VALID_THINKING_LEVELS.has(levelRaw.trim().toUpperCase())
      ? levelRaw.trim().toUpperCase()
      : CORE_PROFILE_DEFAULTS.Thinking_Level;

  const jobTypeRaw = resolved.Job_Type;
  resolved.Job_Type = typeof jobTypeRaw === "string" && jobTypeRaw.trim() ? jobTypeRaw.trim() : DEFAULT_JOB_TYPE;

  const jobInstRaw = resolved.Job_Instructions;
  resolved.Job_Instructions = typeof jobInstRaw === "string" ? jobInstRaw.trim() : "";

  return resolved as CoreProfileResolved;
}

function extractLegacyRows(legacyDoc: Record<string, unknown>): Array<Record<string, unknown>> {
  const clean = core_sanitize_boundary(legacyDoc);
  const fields = Array.isArray(clean.Fields) ? (clean.Fields as Array<Record<string, unknown>>) : [];
  const values = Array.isArray(clean.Values) ? (clean.Values as unknown[][]) : [];
  const is105 = String(clean.Format_Version ?? "").trim() === "105";
  const offset = is105 ? 1 : 0;

  return values
    .filter((row) => Array.isArray(row))
    .map((row) => {
      const rec: Record<string, unknown> = {};
      for (let i = 0; i < fields.length; i += 1) {
        const fname = typeof fields[i]?.name === "string" ? String(fields[i].name).trim() : "";
        if (!fname) continue;
        const colIdx = i + offset;
        if (colIdx < row.length) {
          rec[fname] = row[colIdx];
        }
      }
      return rec;
    });
}

function buildContextualKnowledgeFromLegacy(row: Record<string, unknown>): string {
  const parts: string[] = [];
  for (const key of ["Contextual_Knowledge", "Knowledge_Base", "Directive"]) {
    const val = row[key];
    if (typeof val === "string" && val.trim()) {
      parts.push(val.trim());
    }
  }
  return parts.join("\n\n");
}

/**
 * Non-destructive one-way migration of a legacy BEJSON 104 / 104a / v1 / v2 profile document
 * into a canonical BEJSON 105 AI_Profile_v3 document.
 */
export function ai_profiles_upgrade_to_v3(legacyDoc: Record<string, unknown>): BEJSON105Document {
  if (!legacyDoc || typeof legacyDoc !== "object" || Array.isArray(legacyDoc)) {
    throw new AIException(ERR_AI_PROFILE_MIGRATION_FAILED, "legacyDoc must be an object");
  }
  const fmtVer = String(legacyDoc.Format_Version ?? "").trim();
  if (!["104", "104a", "105"].includes(fmtVer)) {
    throw new AIException(ERR_AI_PROFILE_MIGRATION_FAILED, `unsupported Format_Version "${fmtVer}"`);
  }
  const recTypes = Array.isArray(legacyDoc.Records_Type) ? legacyDoc.Records_Type : [];
  if (recTypes.length === 1 && recTypes[0] === RECORDS_TYPE_V3) {
    throw new AIException(ERR_AI_PROFILE_MIGRATION_FAILED, "document is already AI_Profile_v3");
  }

  const declared = new Set<string>();
  if (Array.isArray(legacyDoc.Fields)) {
    for (const f of legacyDoc.Fields) {
      if (f && typeof f === "object" && typeof (f as Record<string, unknown>).name === "string") {
        declared.add(String((f as Record<string, unknown>).name).trim());
      }
    }
  }
  const requiredMin = ["Name", "Archetype", "Persona", "System_Instruction"];
  const missing = requiredMin.filter((k) => !declared.has(k));
  if (missing.length > 0) {
    throw new AIException(ERR_AI_PROFILE_MIGRATION_FAILED, `missing legacy profile fields: ${missing.join(", ")}`);
  }

  const legacyRows = extractLegacyRows(legacyDoc);
  if (legacyRows.length === 0) {
    throw new AIException(ERR_AI_PROFILE_MIGRATION_FAILED, "legacy profile has no records");
  }

  const carriedParser = OPTIONAL_PARSER_FIELDS.filter(([n]) => declared.has(n));
  const personaDepthFields: Array<readonly [string, string]> = [
    ["Persona_Depth_Enabled", "boolean"],
    ["Irritations", "array"],
    ["Pleasures", "array"],
    ["Stability", "integer"],
    ["Starting_Temper", "integer"],
  ];
  const hasAffective = ["Irritations", "Pleasures", "Stability", "Starting_Temper"].some((k) => declared.has(k));
  const avatarFields: Array<readonly [string, string]> = [
    ["Avatar_Type", "string"],
    ["Avatar_Source_Url", "string"],
    ["Avatar_Data", "string"],
  ];
  const hasAvatar = ["Avatar_Type", "Avatar_Source_Url", "Avatar_Data"].some((k) => declared.has(k));

  const allFields: Array<readonly [string, string]> = [
    ...CORE_PROFILE_FIELDS,
    ...carriedParser,
    ...(hasAffective ? personaDepthFields : []),
    ...(hasAvatar ? avatarFields : []),
  ];

  const out = core_new_document("105", RECORDS_TYPE_V3, allFields);

  for (const row of legacyRows) {
    const rawName = String(row.Name ?? "").trim();
    if (!rawName) {
      throw new AIException(ERR_AI_PROFILE_MIGRATION_FAILED, "legacy record has empty Name");
    }
    const tempRaw = "Temperature" in row ? row.Temperature : row.Creativity;
    const tempNum = Number(tempRaw);
    const tempVal =
      tempRaw !== null && tempRaw !== undefined && Number.isFinite(tempNum)
        ? Math.max(0.0, Math.min(2.0, tempNum))
        : (CORE_PROFILE_DEFAULTS.Temperature as number);

    const maxTokNum = Number(row.Max_Response_Tokens);
    const maxTokVal =
      row.Max_Response_Tokens !== null && row.Max_Response_Tokens !== undefined && Number.isFinite(maxTokNum) && maxTokNum >= 1
        ? Math.round(maxTokNum)
        : (CORE_PROFILE_DEFAULTS.Max_Response_Tokens as number);

    const modelRaw = row.Model_Id;
    const modelVal =
      typeof modelRaw === "string" && modelRaw.trim() ? Resolve_Model_Identifier(modelRaw) : DEFAULT_TEXT_MODEL;

    const rawLevel = typeof row.Thinking_Level === "string" ? row.Thinking_Level.trim().toUpperCase() : "";

    const rec: Record<string, unknown> = {
      Name: rawName,
      Archetype: String(row.Archetype ?? ""),
      Persona: String(row.Persona ?? ""),
      System_Instruction: String(row.System_Instruction ?? ""),
      Active: row.Active !== null && row.Active !== undefined ? Boolean(row.Active) : true,
      Model_Id: modelVal,
      Temperature: tempVal,
      Top_P: "Top_P" in row && typeof row.Top_P === "number" ? row.Top_P : null,
      Top_K: "Top_K" in row && typeof row.Top_K === "number" && Number.isInteger(row.Top_K) ? row.Top_K : null,
      Max_Response_Tokens: maxTokVal,
      Stop_Sequences: Array.isArray(row.Stop_Sequences) ? [...row.Stop_Sequences] : [],
      Thinking_Supported:
        row.Thinking_Supported !== null && row.Thinking_Supported !== undefined
          ? Boolean(row.Thinking_Supported)
          : CORE_PROFILE_DEFAULTS.Thinking_Supported,
      Thinking_Level: VALID_THINKING_LEVELS.has(rawLevel) ? rawLevel : CORE_PROFILE_DEFAULTS.Thinking_Level,
      Include_Thoughts: Boolean(row.Include_Thoughts ?? false),
      Structured_Thoughts_Enabled: Boolean(row.Structured_Thoughts_Enabled ?? false),
      Forbidden_Topics: Array.isArray(row.Forbidden_Topics) ? [...row.Forbidden_Topics] : [],
      Contextual_Knowledge: buildContextualKnowledgeFromLegacy(row),
      Job_Type: String(row.Job_Type ?? row.Job ?? "").trim() || DEFAULT_JOB_TYPE,
      Job_Instructions: String(row.Job_Instructions ?? "").trim(),
    };

    for (const [pname] of carriedParser) {
      rec[pname] = row[pname] ?? null;
    }
    if (hasAffective) {
      const irritations = Array.isArray(row.Irritations) ? [...row.Irritations] : [];
      const pleasures = Array.isArray(row.Pleasures) ? [...row.Pleasures] : [];
      const stability = Number.isInteger(Number(row.Stability)) ? Math.max(1, Math.min(4, Number(row.Stability))) : 2;
      const startTemper = Number.isInteger(Number(row.Starting_Temper))
        ? Math.max(0, Math.min(100, Number(row.Starting_Temper)))
        : 0;
      rec.Persona_Depth_Enabled = Boolean(irritations.length > 0 || pleasures.length > 0 || startTemper > 0);
      rec.Irritations = irritations;
      rec.Pleasures = pleasures;
      rec.Stability = stability;
      rec.Starting_Temper = startTemper;
    }
    if (hasAvatar) {
      rec.Avatar_Type = String(row.Avatar_Type ?? "Emoji");
      rec.Avatar_Source_Url = String(row.Avatar_Source_Url ?? "");
      rec.Avatar_Data = String(row.Avatar_Data ?? "AI");
    }

    try {
      core_add_record(out, rec);
    } catch (err) {
      const detail = err instanceof AIException ? err.detail : String(err);
      throw new AIException(ERR_AI_PROFILE_MIGRATION_FAILED, detail);
    }
  }

  const problems = ai_profiles_problems(out);
  if (problems.length > 0) {
    throw new AIException(ERR_AI_PROFILE_MIGRATION_FAILED, problems.join("; "));
  }
  return out;
}
