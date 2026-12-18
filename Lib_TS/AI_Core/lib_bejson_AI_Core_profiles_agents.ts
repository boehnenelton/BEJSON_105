/**
 * Library:         lib_bejson_AI_Core_profiles_agents.ts
 * Family:          AI_Core
 * Module Purpose:  Opt-in Boolean-Gated Subagent Delegation Contract (ext_subagents) for AI_Profile_v3.
 *                  Atomically attaches subagent orchestration columns, validates workspace/concurrency/turn
 *                  bounds, and compiles deterministic subagent dispatch handoff payloads.
 * Architecture:    BEJSON 105 Multi-AI Gateway (TypeScript Parity of Lib_PY/AI_Core)
 * Version:         1.0.1
 * Release_Version: 320
 * Date:            2026-12-16
 * Author:          Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
 * Format_Creator:  Elton Boehnen
 * RELATIONAL_ID:   c2ab2017-aa62-454d-a3ac-82a0433a72f1
 */

import {
  core_define_field,
  core_field_map,
  core_validate,
  core_write_cell,
  type BEJSON105Document,
} from "./lib_bejson_AI_Core_core_bridge";
import {
  AIException,
  ERR_AI_PROFILE_INVALID,
  ERR_AI_PROFILE_NOT_FOUND,
} from "./lib_bejson_AI_Core_errors";
import { Resolve_Model_Identifier } from "./lib_bejson_AI_Core_models";
import { ai_profile_ext_compile_instruction } from "./lib_bejson_AI_Core_profile_extensions";
import {
  ai_profiles_problems,
  ai_profiles_register_validator_hook,
  ai_profiles_resolve_core,
  ai_profiles_row,
} from "./lib_bejson_AI_Core_profiles";

export const VERSION = "1.0.1";
export const VALID_WORKSPACE_MODES: ReadonlySet<string> = new Set(["inherit", "branch", "share"]);

export const SUBAGENT_PROFILE_FIELDS: ReadonlyArray<readonly [string, string]> = Object.freeze([
  ["Subagents_Enabled", "boolean"],
  ["Subagent_Role", "string"],
  ["Subagent_Description", "string"],
  ["Workspace_Mode", "string"],
  ["Model_Override", "string"],
  ["Tool_Allowlist", "array"],
  ["Max_Concurrent_Subagents", "integer"],
  ["Max_Turn_Budget", "integer"],
  ["Handoff_Schema", "string"],
]);

export const SUBAGENT_PROFILE_DEFAULTS: Readonly<Record<string, unknown>> = Object.freeze({
  Subagents_Enabled: false,
  Subagent_Role: "",
  Subagent_Description: "",
  Workspace_Mode: "inherit",
  Model_Override: "inherit",
  Tool_Allowlist: [],
  Max_Concurrent_Subagents: 3,
  Max_Turn_Budget: 10,
  Handoff_Schema: "",
});

const SUBAGENT_FIELD_TYPES: Record<string, string> = Object.fromEntries(SUBAGENT_PROFILE_FIELDS);
const SUBAGENT_NAMES = new Set(Object.keys(SUBAGENT_FIELD_TYPES));

function copyDefault(key: string): unknown {
  const val = SUBAGENT_PROFILE_DEFAULTS[key];
  return Array.isArray(val) ? [...val] : val;
}

function agentsFieldsProblems(profile: Record<string, unknown>): string[] {
  if (!profile || typeof profile !== "object") return [];
  const problems: string[] = [];
  const declared: Record<string, unknown> = {};
  if (Array.isArray(profile.Fields)) {
    for (const entry of profile.Fields) {
      if (entry && typeof entry === "object" && typeof (entry as Record<string, unknown>).name === "string") {
        const f = entry as Record<string, unknown>;
        declared[String(f.name).trim()] = typeof f.type === "string" ? f.type.trim() : f.type;
      }
    }
  }

  for (const [name, expectedType] of Object.entries(SUBAGENT_FIELD_TYPES)) {
    if (name in declared && declared[name] !== expectedType) {
      problems.push(`subagent field ${name} must be ${expectedType}, is ${declared[name]}`);
    }
  }

  const hasBounded = ["Workspace_Mode", "Max_Concurrent_Subagents", "Max_Turn_Budget"].some((k) => k in declared);
  if (problems.length > 0 || !hasBounded) return problems;

  const fmap = core_field_map(profile);
  const rows = Array.isArray(profile.Values) ? (profile.Values as unknown[][]) : [];
  for (let rIdx = 0; rIdx < rows.length; rIdx += 1) {
    const row = rows[rIdx];
    if (!Array.isArray(row)) continue;
    if ("Workspace_Mode" in fmap && fmap.Workspace_Mode < row.length) {
      const val = row[fmap.Workspace_Mode];
      if (val !== null && val !== undefined && (typeof val !== "string" || !VALID_WORKSPACE_MODES.has(val.trim()))) {
        problems.push(`record ${rIdx}: Workspace_Mode must be inherit, branch, or share`);
      }
    }
    if ("Max_Concurrent_Subagents" in fmap && fmap.Max_Concurrent_Subagents < row.length) {
      const val = row[fmap.Max_Concurrent_Subagents];
      if (val !== null && val !== undefined && (typeof val !== "number" || !Number.isInteger(val) || val < 1)) {
        problems.push(`record ${rIdx}: Max_Concurrent_Subagents must be integer >= 1`);
      }
    }
    if ("Max_Turn_Budget" in fmap && fmap.Max_Turn_Budget < row.length) {
      const val = row[fmap.Max_Turn_Budget];
      if (val !== null && val !== undefined && (typeof val !== "number" || !Number.isInteger(val) || val < 1 || val > 50)) {
        problems.push(`record ${rIdx}: Max_Turn_Budget must be integer 1..50`);
      }
    }
  }
  return problems;
}

ai_profiles_register_validator_hook(agentsFieldsProblems);

export function ai_profile_agents_validate(profile: Record<string, unknown>): string[] {
  if (!profile || typeof profile !== "object") return ["not a document"];
  const problems = core_validate(profile).map((p) => `core: ${p}`);
  for (const cp of ai_profiles_problems(profile)) {
    if (!problems.includes(cp)) problems.push(cp);
  }
  for (const ap of agentsFieldsProblems(profile)) {
    if (!problems.includes(ap)) problems.push(ap);
  }
  return problems;
}

export function ai_profile_agents_attach(
  profile: BEJSON105Document,
  values: Record<string, unknown>,
  recordIndex = 0,
): BEJSON105Document {
  const preProblems = ai_profiles_problems(profile);
  if (preProblems.length > 0) {
    throw new AIException(ERR_AI_PROFILE_INVALID, `invalid core profile: ${preProblems.join("; ")}`);
  }
  if (recordIndex < 0 || recordIndex >= profile.Values.length) {
    throw new AIException(ERR_AI_PROFILE_NOT_FOUND, `record ${recordIndex}`);
  }
  for (const k of Object.keys(values || {})) {
    if (!SUBAGENT_NAMES.has(k.trim())) {
      throw new AIException(ERR_AI_PROFILE_INVALID, `unknown subagent field "${k}"`);
    }
  }

  const staged = JSON.parse(JSON.stringify(profile)) as BEJSON105Document;
  const fmap = core_field_map(staged);
  const newlyDefined = new Set<string>();
  for (const [fname, ftype] of SUBAGENT_PROFILE_FIELDS) {
    if (!(fname in fmap)) {
      core_define_field(staged, fname, ftype);
      newlyDefined.add(fname);
    }
  }

  const recordUuid = String(staged.Values[recordIndex][0]);
  for (const [fname] of SUBAGENT_PROFILE_FIELDS) {
    let cellVal: unknown;
    if (fname in values) {
      cellVal = values[fname];
    } else if (newlyDefined.has(fname)) {
      cellVal = copyDefault(fname);
    } else {
      continue;
    }
    if (fname === "Model_Override" && typeof cellVal === "string" && cellVal.trim() && cellVal.trim() !== "inherit") {
      cellVal = Resolve_Model_Identifier(cellVal);
    }
    core_write_cell(staged, recordUuid, fname, cellVal);
  }

  const postProblems = ai_profile_agents_validate(staged);
  if (postProblems.length > 0) {
    throw new AIException(ERR_AI_PROFILE_INVALID, postProblems.join("; "));
  }

  profile.Fields = staged.Fields;
  profile.Values = staged.Values;
  delete profile._bejson_field_map;
  core_field_map(profile);
  return profile;
}

export function ai_profile_agents_is_enabled(profile: Record<string, unknown>, recordIndex = 0): boolean {
  const raw = ai_profiles_row(profile, recordIndex);
  return raw.Subagents_Enabled === true;
}

export function ai_profile_agents_resolve(
  profile: Record<string, unknown>,
  recordIndex = 0,
): Record<string, unknown> | null {
  if (!ai_profile_agents_is_enabled(profile, recordIndex)) return null;
  const raw = ai_profiles_row(profile, recordIndex);
  const resolved: Record<string, unknown> = {};
  for (const [fname] of SUBAGENT_PROFILE_FIELDS) {
    let val = raw[fname];
    if (val === null || val === undefined) {
      val = copyDefault(fname);
    } else if (Array.isArray(val)) {
      val = [...val];
    }
    resolved[fname] = val;
  }
  const modelOverride = String(resolved.Model_Override ?? "inherit").trim();
  resolved.Model_Override =
    modelOverride && modelOverride !== "inherit" ? Resolve_Model_Identifier(modelOverride) : "inherit";
  return resolved;
}

export interface SubagentHandoffPayload {
  profile_name: string;
  role: string;
  description: string;
  system_instruction: string;
  task_prompt: string;
  workspace_mode: string;
  model: string;
  tool_allowlist: string[];
  max_concurrent_subagents: number;
  max_turn_budget: number;
  handoff_schema: string;
}

export function ai_profile_agents_build_handoff(
  profile: Record<string, unknown>,
  taskPrompt: string,
  recordIndex = 0,
): SubagentHandoffPayload {
  const sub = ai_profile_agents_resolve(profile, recordIndex);
  if (sub === null) {
    throw new AIException(ERR_AI_PROFILE_INVALID, "Subagents_Enabled is false; cannot build subagent handoff");
  }
  const cleanPrompt = String(taskPrompt ?? "").trim();
  if (!cleanPrompt) {
    throw new AIException(ERR_AI_PROFILE_INVALID, "taskPrompt must be a non-empty string");
  }
  const core = ai_profiles_resolve_core(profile, recordIndex);
  const compiledInstruction = ai_profile_ext_compile_instruction(profile, recordIndex);
  const effectiveModel = sub.Model_Override === "inherit" ? core.Model_Id : String(sub.Model_Override);

  return {
    profile_name: core.Name,
    role: String(sub.Subagent_Role || core.Archetype || core.Name),
    description: String(sub.Subagent_Description ?? ""),
    system_instruction: compiledInstruction,
    task_prompt: cleanPrompt,
    workspace_mode: String(sub.Workspace_Mode ?? "inherit"),
    model: effectiveModel,
    tool_allowlist: Array.isArray(sub.Tool_Allowlist) ? sub.Tool_Allowlist.map(String) : [],
    max_concurrent_subagents: Number(sub.Max_Concurrent_Subagents ?? 3),
    max_turn_budget: Number(sub.Max_Turn_Budget ?? 10),
    handoff_schema: String(sub.Handoff_Schema ?? ""),
  };
}
